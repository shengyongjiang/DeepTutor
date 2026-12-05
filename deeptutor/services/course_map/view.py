"""Shape course map + progress into the payloads the Course Map UI renders.

Pure functions over the two documents: the router resolves the workspace, the
store loads the files, and this module decides what a page needs so the numbers
in the header and the pills in the rows can never disagree.
"""

from __future__ import annotations

from typing import Any

from deeptutor.services.course_map.files import lecture_slides_file
from deeptutor.services.course_map.models import (
    ConceptCluster,
    ConceptProgress,
    CourseConcept,
    CourseLecture,
    CourseMap,
    CourseProgress,
    LectureProgress,
    PaperProgress,
)


def _lecture_progress(progress: CourseProgress, number: int) -> LectureProgress:
    row = progress.lectures.get(str(number))
    return row if isinstance(row, LectureProgress) else LectureProgress()


def _paper_progress(progress: CourseProgress, paper_id: str) -> PaperProgress:
    row = progress.papers.get(paper_id)
    return row if isinstance(row, PaperProgress) else PaperProgress()


def _concept_progress(progress: CourseProgress, concept_id: str) -> ConceptProgress:
    row = progress.concepts.get(concept_id)
    return row if isinstance(row, ConceptProgress) else ConceptProgress()


def _reading_counts(lecture: CourseLecture) -> tuple[int, int]:
    required = sum(1 for row in lecture.readings if row.required)
    return len(lecture.readings), required


def lecture_summary(lecture: CourseLecture, progress: CourseProgress) -> dict[str, Any]:
    """One Course Map row: identity, what it contains, and its learner state."""
    state = _lecture_progress(progress, lecture.n)
    readings, required = _reading_counts(lecture)
    video = lecture.videos.youtube or (lecture.videos.zh.url if lecture.videos.zh else "")
    return {
        "n": lecture.n,
        "title": lecture.title,
        "zh": lecture.zh,
        "module": lecture.module,
        "date": lecture.date,
        "status": state.status,
        "watched": state.watched,
        "slides_done": state.slides,
        "notes_done": state.notes,
        "updated_at": state.updated_at,
        "video_url": video,
        "video_seconds": _video_seconds(lecture),
        "slide_pages": lecture.slides.pages,
        "has_slides": bool(lecture.slides.pages or lecture.slides.reading_material_id),
        "readings": readings,
        "readings_required": required,
        "quiz_count": lecture.quiz_count,
        "concepts": len(lecture.concepts),
        "mastery_topic_id": lecture.mastery_topic_id,
        "practice_category_id": lecture.practice_category_id,
        "notebook_id": lecture.notebook_id,
    }


def _video_seconds(lecture: CourseLecture) -> int:
    seconds = [row.seconds for row in (lecture.videos.en, lecture.videos.zh) if row and row.seconds]
    return max(seconds) if seconds else 0


def course_stats(course: CourseMap) -> dict[str, int]:
    papers = 0
    quiz = 0
    slide_pages = 0
    concepts = 0
    for lecture in course.lectures:
        papers += len(lecture.readings)
        quiz += lecture.quiz_count
        slide_pages += lecture.slides.pages
        concepts += len(lecture.concepts)
    return {
        "lectures": len(course.lectures),
        "slide_pages": slide_pages,
        "papers": papers,
        "quiz": quiz,
        "concepts": concepts,
    }


def progress_stats(course: CourseMap, progress: CourseProgress) -> dict[str, int]:
    counts = {"new": 0, "doing": 0, "done": 0, "blocked": 0}
    watched = slides = notes = 0
    for lecture in course.lectures:
        state = _lecture_progress(progress, lecture.n)
        counts[state.status] = counts.get(state.status, 0) + 1
        watched += int(state.watched)
        slides += int(state.slides)
        notes += int(state.notes)
    total = len(course.lectures)
    return {
        "total": total,
        **counts,
        "watched": watched,
        "slides": slides,
        "notes": notes,
        "percent": round(counts["done"] * 100 / total) if total else 0,
    }


def paper_stats(course: CourseMap, progress: CourseProgress) -> dict[str, int]:
    counts = {"unread": 0, "read": 0, "reread": 0, "skip": 0, "rated": 0}
    for lecture in course.lectures:
        for reading in lecture.readings:
            state = _paper_progress(progress, reading.id)
            counts[state.status] = counts.get(state.status, 0) + 1
            counts["rated"] += int(state.rating > 0)
    return counts


def overview(course: CourseMap, progress: CourseProgress) -> dict[str, Any]:
    return {
        "configured": True,
        "course": course.model_dump(
            include={
                "slug",
                "name",
                "title",
                "semester",
                "updated_at",
                "course_url",
            }
        ),
        "stats": course_stats(course),
        "progress": progress_stats(course, progress),
        "papers": paper_stats(course, progress),
        "modules": [row.model_dump() for row in course.modules],
        "lectures": [lecture_summary(row, progress) for row in course.lectures],
    }


def lecture_payload(
    course: CourseMap,
    progress: CourseProgress,
    lecture: CourseLecture,
) -> dict[str, Any]:
    """The single-lecture hub: everything about one lecture plus its state."""
    numbers = [row.n for row in course.lectures]
    index = numbers.index(lecture.n)
    state = _lecture_progress(progress, lecture.n)
    readings = []
    for reading in lecture.readings:
        paper = _paper_progress(progress, reading.id)
        readings.append(
            reading.model_dump()
            | {
                "paper_status": paper.status,
                "rating": paper.rating,
                "paper_updated_at": paper.updated_at,
            }
        )
    return {
        "configured": True,
        "course": course.model_dump(
            include={"slug", "name", "title", "semester", "updated_at", "course_url"}
        ),
        "lecture": {
            # Importer-only fields ride along rather than being dropped: a field
            # the UI does not know yet is still worth reading from the JSON.
            **(lecture.model_extra or {}),
            "n": lecture.n,
            "title": lecture.title,
            "zh": lecture.zh,
            "module": lecture.module,
            "date": lecture.date,
            "videos": lecture.videos.model_dump(),
            "slides": lecture.slides.model_dump(),
            "readings": readings,
            "concepts": [row.model_dump() for row in lecture.concepts],
            "checks": [row.model_dump() for row in lecture.checks],
            "mastery_topic_id": lecture.mastery_topic_id,
            "practice_category_id": lecture.practice_category_id,
            "quiz_count": lecture.quiz_count,
            "notebook_id": lecture.notebook_id,
        },
        "progress": state.model_dump(),
        "navigation": {
            "total": len(numbers),
            "previous": numbers[index - 1] if index > 0 else None,
            "next": numbers[index + 1] if index < len(numbers) - 1 else None,
        },
    }


def _course_concepts(course: CourseMap) -> list[CourseConcept]:
    """The course-wide concept list, derived from lectures for older maps.

    A map written before the graph existed only carries a few concepts per
    lecture. Falling back to those keeps the page useful instead of showing an
    empty canvas, and the importer fills the real list on its next run.
    """
    if course.concepts:
        return list(course.concepts)
    out: list[CourseConcept] = []
    seen: set[str] = set()
    for lecture in course.lectures:
        for row in lecture.concepts:
            if not row.id or row.id in seen:
                continue
            seen.add(row.id)
            out.append(row.model_copy(update={"lecture": row.lecture or lecture.n}))
    return out


def cluster_rows(course: CourseMap, concepts: list[CourseConcept]) -> list[dict[str, Any]]:
    """Bands in the order the course declares, then any cluster only concepts name."""
    declared: list[tuple[int, int, str, ConceptCluster]] = []
    for index, (key, cluster) in enumerate(course.clusters.items()):
        # An explicit order wins; otherwise the declaration itself is the order,
        # so a course that never numbered its bands still reads top to bottom.
        declared.append((cluster.order or index, index, key, cluster))
    declared.sort(key=lambda row: (row[0], row[1]))
    rows = [
        {
            "id": key,
            "zh": cluster.zh or key,
            "en": cluster.en,
            "color": cluster.color,
            "order": position,
        }
        for position, (_order, _index, key, cluster) in enumerate(declared)
    ]
    known = {row["id"] for row in rows}
    for concept in concepts:
        if not concept.cluster or concept.cluster in known:
            continue
        known.add(concept.cluster)
        rows.append(
            {
                "id": concept.cluster,
                "zh": concept.cluster_zh or concept.cluster,
                "en": "",
                "color": "",
                "order": len(rows),
            }
        )
    return rows


def _graph_edges(
    concepts: list[CourseConcept], ids: set[str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Directed prerequisite edges plus each confusable pair exactly once."""
    pre_edges: list[dict[str, Any]] = []
    vs_edges: list[dict[str, Any]] = []
    seen_pre: set[tuple[str, str]] = set()
    seen_vs: set[tuple[str, str]] = set()
    for concept in concepts:
        for prereq in concept.pre:
            pair = (prereq, concept.id)
            # An edge to a concept this course does not have would dangle; a
            # self-reference would draw a loop nobody can read.
            if prereq == concept.id or prereq not in ids or pair in seen_pre:
                continue
            seen_pre.add(pair)
            pre_edges.append({"source": prereq, "target": concept.id, "kind": "pre"})
        for other in concept.vs:
            if other == concept.id or other not in ids:
                continue
            pair = (min(concept.id, other), max(concept.id, other))
            if pair in seen_vs:
                continue
            seen_vs.add(pair)
            vs_edges.append({"source": pair[0], "target": pair[1], "kind": "vs"})
    return pre_edges, vs_edges


def concept_nodes(course: CourseMap, progress: CourseProgress) -> list[dict[str, Any]]:
    """Every concept, with its mastery and the lecture it can jump back to."""
    concepts = _course_concepts(course)
    ids = {row.id for row in concepts if row.id}
    lectures = {row.n: row for row in course.lectures}
    deck: dict[int, bool] = {}
    clusters = {row["id"]: row for row in cluster_rows(course, concepts)}
    nodes: list[dict[str, Any]] = []
    for concept in concepts:
        if not concept.id:
            continue
        lecture = lectures.get(concept.lecture)
        state = _lecture_progress(progress, concept.lecture) if lecture else LectureProgress()
        if concept.lecture not in deck:
            found = lecture_slides_file(course, lecture) if lecture else None
            deck[concept.lecture] = found is not None
        nodes.append(
            {
                "id": concept.id,
                "zh": concept.zh or concept.en or concept.id,
                "en": concept.en,
                "cluster": concept.cluster,
                "cluster_zh": concept.cluster_zh
                or (clusters[concept.cluster].get("zh") if concept.cluster in clusters else "")
                or concept.cluster,
                "lecture": concept.lecture,
                "lecture_title": (lecture.zh or lecture.title) if lecture else "",
                "lecture_status": state.status,
                "mastery_topic_id": lecture.mastery_topic_id if lecture else "",
                "reading_workspace_id": lecture.slides.reading_workspace_id if lecture else "",
                "reading_material_id": lecture.slides.reading_material_id if lecture else "",
                "has_raw_pdf": deck[concept.lecture],
                "pages": concept.pages or ([concept.page] if concept.page else []),
                "definition": concept.definition,
                "why": concept.why,
                # Only edges both ends can draw: an unknown id is a typo in the
                # source bundle, not a node this page can jump to.
                "pre": [row for row in concept.pre if row in ids and row != concept.id],
                "vs": [row for row in concept.vs if row in ids and row != concept.id],
                "level": _concept_progress(progress, concept.id).level,
            }
        )
    order = {row["id"]: row["order"] for row in clusters.values()}
    nodes.sort(
        key=lambda row: (order.get(row["cluster"], 0), row["cluster"], row["lecture"], row["zh"])
    )
    return nodes


def graph_stats(nodes: list[dict[str, Any]], pre_edges: int, vs_edges: int) -> dict[str, Any]:
    levels = [0, 0, 0, 0]
    for row in nodes:
        levels[int(row["level"])] += 1
    return {
        "total": len(nodes),
        "levels": levels,
        "pre_edges": pre_edges,
        "vs_edges": vs_edges,
    }


def concept_graph(course: CourseMap, progress: CourseProgress) -> dict[str, Any]:
    """The concept graph page: bands, nodes, deduplicated edges and its KPIs."""
    concepts = _course_concepts(course)
    nodes = concept_nodes(course, progress)
    pre_edges, vs_edges = _graph_edges(concepts, {row["id"] for row in nodes})
    return {
        "configured": True,
        "course": course.model_dump(
            include={"slug", "name", "title", "semester", "updated_at", "course_url"}
        ),
        "clusters": cluster_rows(course, concepts),
        "concepts": nodes,
        "edges": pre_edges + vs_edges,
        "stats": graph_stats(nodes, len(pre_edges), len(vs_edges)),
    }


__all__ = [
    "cluster_rows",
    "concept_graph",
    "concept_nodes",
    "course_stats",
    "graph_stats",
    "lecture_payload",
    "lecture_summary",
    "overview",
    "paper_stats",
    "progress_stats",
]
