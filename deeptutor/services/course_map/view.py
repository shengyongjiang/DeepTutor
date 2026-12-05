"""Shape course map + progress into the payloads the Course Map UI renders.

Pure functions over the two documents: the router resolves the workspace, the
store loads the files, and this module decides what a page needs so the numbers
in the header and the pills in the rows can never disagree.
"""

from __future__ import annotations

from typing import Any

from deeptutor.services.course_map.models import (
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


__all__ = [
    "course_stats",
    "lecture_payload",
    "lecture_summary",
    "overview",
    "paper_stats",
    "progress_stats",
]
