#!/usr/bin/env python3
"""Import one study-space course into a DeepTutor Space's Course Map.

A Space either has a course map or it does not: this script writes
``<space data>/courses/course_map.json`` (read-only afterwards, owned by the
app) and, on first import, seeds ``course_progress.json`` from the browser-side
sync snapshot. Everything it links — MasteryTopic, Reading collection and
material, Practice category, Notebook — is discovered in the Space's own
stores, so the lecture hub opens the learner's real objects instead of a
second copy of the course.

Read-only inputs, never written:

* ``<source-dir>/<slug>.js`` — the built course bundle (``window.SH_COURSE_DATA``)
* ``--sync-file`` — the personal sync snapshot (lecture status, paper ratings)
* the Space's ``mastery.sqlite3``, ``reading/_catalog.sqlite3``,
  ``chat_history.db`` and ``notebooks_index.json``

Nothing here talks to the running server, so it is safe to run against a
container-less checkout. ``--dry-run`` is the default: it prints the
reconciliation table and changes nothing.

    python3 scripts/import_study_space_course_map.py --dry-run
    python3 scripts/import_study_space_course_map.py --apply
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Any, Iterable

# This checkout has no opinion about where a learner keeps their study-space
# export, so the locations come from the environment; pass the flags instead
# when running it once by hand.
DEFAULT_SOURCE_DIR = os.environ.get("STUDY_SPACE_DATA_DIR", "")
DEFAULT_DATA_ROOT = os.environ.get("DEEPTUTOR_DATA_ROOT", "")
DEFAULT_SYNC_FILE = os.environ.get("STUDY_SPACE_SYNC_FILE", "")
# The deployment bind-mounts its data root at this path, so a slide PDF stored
# under the Space's data directory is reachable inside the container under the
# same relative path. Host paths would be meaningless there.
DEFAULT_CONTAINER_ROOT = os.environ.get("DEEPTUTOR_CONTAINER_DATA_ROOT", "/app/data")

LECTURE_LABEL = re.compile(r"^L(\d{1,2})\b")
STATUS_FROM_SYNC = {
    "done": "done",
    "complete": "done",
    "blocked": "blocked",
    "doing": "doing",
    "in_progress": "doing",
    "started": "doing",
    "new": "new",
    "": "new",
}
PAPER_STATUS_FROM_SYNC = {
    "": "unread",
    "unread": "unread",
    "skim": "read",
    "read": "read",
    "done": "read",
    "reread": "reread",
    "review": "reread",
    "skip": "skip",
    "skipped": "skip",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# inputs
# --------------------------------------------------------------------------- #


BUNDLE_ASSIGNMENT = re.compile(r"window\.SH_COURSE_DATA\[[^\]]*\]\s*=\s*")


def load_course_bundle(path: Path) -> dict[str, Any]:
    """The course JSON lives inside a ``window.SH_COURSE_DATA[...] = {...};`` line."""
    raw = path.read_text(encoding="utf-8")
    match = BUNDLE_ASSIGNMENT.search(raw)
    start = match.end() if match else raw.find("{")
    if start < 0:
        raise ValueError(f"no course payload in {path}")
    payload, _end = json.JSONDecoder().raw_decode(raw[start:])
    if not isinstance(payload, dict):
        raise ValueError(f"course payload is not an object in {path}")
    return payload


def discover_courses(source_dir: Path) -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for path in sorted(source_dir.glob("*.js")):
        if path.name == "index.js":
            continue
        out.append((path.stem, path))
    return out


def course_name(course: dict[str, Any]) -> str:
    return str(
        (course.get("meta") or {}).get("name") or (course.get("course") or {}).get("name") or ""
    )


def lecture_of_label(text: str) -> int | None:
    match = LECTURE_LABEL.match(str(text or "").strip())
    return int(match.group(1)) if match else None


@dataclass
class Space:
    workspace_id: str
    display_name: str
    kind: str
    host_root: Path
    data_dir: Path

    @property
    def courses_dir(self) -> Path:
        return self.data_dir / "courses"


def read_spaces(data_root: Path, container_root: str) -> list[Space]:
    catalog = data_root / "user" / ".runtime" / "workspaces.sqlite3"
    if not catalog.is_file():
        return []
    spaces: list[Space] = []
    connection = sqlite3.connect(f"file:{catalog}?mode=ro", uri=True)
    try:
        rows = connection.execute("select id, payload from workspaces").fetchall()
    finally:
        connection.close()
    prefix = container_root.rstrip("/")
    for workspace_id, payload in rows:
        try:
            row = json.loads(payload)
        except (TypeError, ValueError):
            continue
        raw_path = str(row.get("path") or "")
        if prefix and raw_path.startswith(prefix + "/"):
            host_root = data_root / raw_path[len(prefix) + 1 :]
        elif prefix and raw_path == prefix:
            host_root = data_root
        else:
            host_root = Path(raw_path) if raw_path else data_root / "user"
        kind = str(row.get("kind") or "workspace")
        if kind == "workspace":
            data_dir = host_root / ".deeptutor" / "data" / "user" / "workspace"
            if not data_dir.is_dir():
                fallback = data_root / "user" / "workspace"
                data_dir = fallback if fallback.is_dir() else data_dir
        else:
            data_dir = data_root / "user" / "workspace"
        spaces.append(
            Space(
                workspace_id=str(workspace_id),
                display_name=str(row.get("display_name") or ""),
                kind=kind,
                host_root=host_root,
                data_dir=data_dir,
            )
        )
    return spaces


def _name_key(text: str) -> str:
    """Course names differ in punctuation and trailing description; compare on letters."""
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def match_space(spaces: Iterable[Space], name: str) -> Space | None:
    """The Space a course belongs to, by the display name the migration created.

    A migration named the Space after the course but added a description
    ("UC Berkeley CS294 · Advanced LLM Agents"), while the course bundle calls
    itself "UC Berkeley CS294/194-280". Comparing the leading course code — the
    longest common prefix, at least eight characters so a shared university
    name cannot pair two unrelated courses — is what survives both.
    """
    wanted = _name_key(name)
    if not wanted:
        return None
    candidates = [space for space in spaces if space.kind == "workspace"]
    for space in candidates:
        if _name_key(space.display_name) == wanted:
            return space
    best: tuple[int, Space] | None = None
    for space in candidates:
        other = _name_key(space.display_name)
        if not other:
            continue
        prefix = 0
        for left, right in zip(wanted, other):
            if left != right:
                break
            prefix += 1
        # A shared university name is not an identification. The match counts
        # when the course name is contained whole ("CMU 11-768" inside
        # "CMU 11-768 · LLM Agents") or the shared prefix is long enough to be a
        # course code — and either way the prefix must contain a digit.
        whole = prefix == len(wanted) and prefix >= 6
        if (whole or prefix >= 10) and any(character.isdigit() for character in wanted[:prefix]):
            if best is None or prefix > best[0]:
                best = (prefix, space)
    return best[1] if best else None


def open_readonly(path: Path) -> sqlite3.Connection | None:
    if not path.is_file():
        return None
    try:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        return None


def mastery_topics(data_dir: Path, warnings: list[str]) -> dict[int, str]:
    """Lecture number -> MasteryTopic id, matched on the topic's ``L01`` label."""
    database = data_dir / "learning" / "mastery" / "mastery.sqlite3"
    connection = open_readonly(database)
    if connection is None:
        return {}
    try:
        rows = connection.execute(
            "select path_id, goal, description, updated_at from mastery_topic_meta"
            " order by updated_at desc"
        ).fetchall()
    except sqlite3.Error as exc:
        warnings.append(f"{database.name}: {exc}")
        return {}
    finally:
        connection.close()
    found: dict[int, str] = {}
    for path_id, goal, description, _updated in rows:
        lecture = lecture_of_label(description) or lecture_of_label(goal)
        if lecture is None or lecture in found:
            continue
        found[lecture] = str(path_id)
    return found


@dataclass
class ReadingIndex:
    collections: dict[int, str] = field(default_factory=dict)
    by_filename: dict[str, str] = field(default_factory=dict)
    collection_of: dict[str, str] = field(default_factory=dict)

    def material_of(self, filename: str, sha: str = "") -> tuple[str, str]:
        """(collection id, material id) for one source file, best effort."""
        material = self.by_filename.get(filename, "")
        if not material and len(sha) >= 12:
            for known, value in self.by_filename.items():
                if value.startswith(sha[:12]):
                    material = value
                    break
        return (self.collection_of.get(material, ""), material)


def reading_index(data_dir: Path, warnings: list[str]) -> ReadingIndex:
    catalog = data_dir / "reading" / "_catalog.sqlite3"
    index = ReadingIndex()
    connection = open_readonly(catalog)
    if connection is None:
        return index
    try:
        for workspace_id, title in connection.execute(
            "select workspace_id, title from reading_workspaces"
        ):
            lecture = lecture_of_label(title)
            if lecture is not None and lecture not in index.collections:
                index.collections[lecture] = str(workspace_id)
        for material_id, filename in connection.execute(
            "select material_id, filename from reading_materials"
        ):
            index.by_filename[str(filename)] = str(material_id)
        for workspace_id, material_id in connection.execute(
            "select workspace_id, material_id from reading_workspace_materials"
        ):
            index.collection_of[str(material_id)] = str(workspace_id)
    except sqlite3.Error as exc:
        warnings.append(f"{catalog.name}: {exc}")
    finally:
        connection.close()
    return index


def practice_categories(data_dir: Path, warnings: list[str]) -> dict[int, int]:
    """Lecture number -> Practice category id, matched on the category label."""
    database = data_dir.parent / "chat_history.db"
    connection = open_readonly(database)
    if connection is None:
        return {}
    try:
        rows = connection.execute("select id, name from notebook_categories").fetchall()
    except sqlite3.Error as exc:
        warnings.append(f"{database.name}: {exc}")
        return {}
    finally:
        connection.close()
    found: dict[int, int] = {}
    for category_id, name in rows:
        lecture = lecture_of_label(name)
        if lecture is None or lecture in found:
            continue
        found[lecture] = int(category_id)
    return found


def notebook_id(data_dir: Path, display_name: str, warnings: list[str]) -> str:
    index = data_dir / "notebook" / "notebooks_index.json"
    if not index.is_file():
        return ""
    try:
        payload = json.loads(index.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        warnings.append(f"{index.name}: {exc}")
        return ""
    rows = [row for row in (payload.get("notebooks") or []) if isinstance(row, dict)]
    stem = display_name.split("·", 1)[0].strip()
    for row in rows:
        if stem and str(row.get("name") or "").startswith(stem):
            return str(row.get("id") or "")
    return str(rows[0].get("id") or "") if len(rows) == 1 else ""


# --------------------------------------------------------------------------- #
# course -> course_map.json
# --------------------------------------------------------------------------- #


@dataclass
class Matching:
    mastery: dict[int, str] = field(default_factory=dict)
    reading: ReadingIndex = field(default_factory=ReadingIndex)
    practice: dict[int, int] = field(default_factory=dict)
    notebook: str = ""


def concept_pages(concept: dict[str, Any]) -> list[int]:
    """The slide pages a concept is anchored to, in the order the source ranked them."""
    out: list[int] = []
    for row in concept.get("pages") or []:
        page = row.get("p") if isinstance(row, dict) else row
        if isinstance(page, bool) or not isinstance(page, int) or page <= 0:
            continue
        if page not in out:
            out.append(page)
    return out


def concept_payload(concept: dict[str, Any], lecture: int) -> dict[str, Any]:
    pages = concept_pages(concept) if concept.get("lecture") == lecture else []
    return {
        "id": str(concept.get("id") or ""),
        "name": str(concept.get("en") or ""),
        "zh": str(concept.get("zh") or ""),
        "definition": str(concept.get("def") or concept.get("definition") or ""),
        "page": pages[0] if pages else 0,
        "pages": pages,
        "cluster": str(concept.get("cluster") or ""),
        "cluster_zh": str(concept.get("clusterZh") or ""),
        "why": str(concept.get("why") or ""),
        "pre": [str(row) for row in (concept.get("pre") or []) if str(row)],
        "vs": [str(row) for row in (concept.get("vs") or []) if str(row)],
    }


def cluster_rows(course: dict[str, Any]) -> dict[str, Any]:
    """Cluster bands, in the order the course declares them.

    The bundle's object order *is* the band order (foundations first); an
    explicit ``order`` wins so a course can say so itself.
    """
    out: dict[str, Any] = {}
    for index, (key, row) in enumerate((course.get("clusters") or {}).items()):
        if not isinstance(row, dict):
            continue
        order = row.get("order")
        out[str(key)] = {
            "zh": str(row.get("zh") or key),
            "en": str(row.get("en") or ""),
            "color": str(row.get("color") or ""),
            "order": order if isinstance(order, int) and not isinstance(order, bool) else index,
        }
    return out


def concept_rows(course: dict[str, Any]) -> list[dict[str, Any]]:
    """Every concept the graph draws, with both edge kinds and its slide pages."""
    clusters = course.get("clusters") or {}
    rows: list[dict[str, Any]] = []
    for row in course.get("concepts") or []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        cluster = str(row.get("cluster") or "")
        declared = clusters.get(cluster) if isinstance(clusters.get(cluster), dict) else {}
        rows.append(
            {
                "id": str(row.get("id")),
                "zh": str(row.get("zh") or row.get("en") or ""),
                "en": str(row.get("en") or ""),
                "cluster": cluster,
                # The source repeats the band name on every concept; the
                # cluster's own name is the fallback so the two cannot drift.
                "cluster_zh": str(row.get("clusterZh") or declared.get("zh") or ""),
                "lecture": int(row.get("lecture") or 0),
                "pages": concept_pages(row),
                "definition": str(row.get("def") or row.get("definition") or ""),
                "why": str(row.get("why") or ""),
                "pre": [str(item) for item in (row.get("pre") or []) if str(item)],
                "vs": [str(item) for item in (row.get("vs") or []) if str(item)],
            }
        )
    return rows


def graph_edges(course_map: dict[str, Any]) -> tuple[int, int]:
    """Unique prerequisite edges and unique confusable pairs, as the API counts them."""
    ids = {str(row.get("id")) for row in course_map.get("concepts") or []}
    pre: set[tuple[str, str]] = set()
    vs: set[tuple[str, str]] = set()
    for row in course_map.get("concepts") or []:
        concept_id = str(row.get("id"))
        for prereq in row.get("pre") or []:
            if str(prereq) in ids and str(prereq) != concept_id:
                pre.add((str(prereq), concept_id))
        for other in row.get("vs") or []:
            if str(other) in ids and str(other) != concept_id:
                vs.add((min(concept_id, str(other)), max(concept_id, str(other))))
    return len(pre), len(vs)


def slide_plan(
    course: dict[str, Any], source_root: Path, courses_dir: Path, container_root: str
) -> list[tuple[Path, Path]]:
    """(source PDF, destination in the Space's courses/slides)."""
    plan: list[tuple[Path, Path]] = []
    for lecture in course.get("lectures") or []:
        slides = lecture.get("slides") or {}
        raw = str(slides.get("path") or "")
        if not raw.endswith(".pdf"):
            continue
        source = (source_root / raw).resolve()
        if not source.is_file():
            continue
        plan.append((source, courses_dir / "slides" / f"L{int(lecture.get('n') or 0):02d}.pdf"))
    return plan


def build_course_map(
    slug: str,
    course: dict[str, Any],
    matching: Matching,
    source_dir: Path,
    source_root: Path,
    container_courses_dir: str,
    slide_paths: dict[int, str],
) -> dict[str, Any]:
    meta = course.get("meta") or {}
    described = course.get("course") or {}
    concepts = {
        str(row.get("id")): row
        for row in (course.get("concepts") or [])
        if isinstance(row, dict) and row.get("id")
    }
    quiz_by_lecture: dict[int, int] = {}
    for row in course.get("quiz") or []:
        if not isinstance(row, dict):
            continue
        number = int(row.get("lecture") or 0)
        quiz_by_lecture[number] = quiz_by_lecture.get(number, 0) + 1

    modules = []
    for position, module in enumerate(course.get("modules") or [], start=1):
        modules.append(
            {
                "id": str(module.get("id") or f"m{position}"),
                "name": str(module.get("zh") or module.get("en") or ""),
                "name_en": str(module.get("en") or ""),
                "lectures": [int(n) for n in (module.get("lectures") or [])],
            }
        )

    lectures = []
    for row in course.get("lectures") or []:
        number = int(row.get("n") or 0)
        slides = row.get("slides") or {}
        videos = row.get("videos") or {}
        youtube = str(row.get("youtube") or (videos.get("yt") or {}).get("url") or "")
        collection_id, slide_material = matching.reading.material_of(
            Path(str(slides.get("path") or "")).name
        )
        readings = []
        seen: set[str] = set()
        for source_row in row.get("readings") or []:
            if not isinstance(source_row, dict):
                continue
            filename = Path(str(source_row.get("path") or "")).name
            paper_id = str(source_row.get("sha") or source_row.get("id") or filename or "")
            if not paper_id or paper_id in seen:
                continue
            seen.add(paper_id)
            paper_collection, paper_material = matching.reading.material_of(
                filename, str(source_row.get("sha") or "")
            )
            readings.append(
                {
                    "id": paper_id,
                    "label": str(source_row.get("label") or filename),
                    "type": str(source_row.get("type") or ""),
                    "required": str(source_row.get("group") or "readings") == "readings",
                    "pages": int(source_row.get("pages") or 0),
                    "url": str(source_row.get("url") or ""),
                    "path": "",
                    "reading_workspace_id": paper_collection,
                    "reading_material_id": paper_material,
                    "note": str(source_row.get("note") or ""),
                }
            )

        lecture_concepts = []
        for entry in row.get("concepts") or []:
            concept = concepts.get(str(entry)) if not isinstance(entry, dict) else entry
            if concept:
                lecture_concepts.append(concept_payload(concept, number))

        lectures.append(
            {
                "n": number,
                "title": str(row.get("title") or ""),
                "zh": str(row.get("zh") or ""),
                "module": str(row.get("module") or ""),
                "date": str(row.get("date") or ""),
                "videos": {
                    "youtube": youtube,
                    "en": _video(videos.get("en")),
                    "zh": _video(videos.get("zh")),
                },
                "slides": {
                    "label": str(slides.get("label") or ""),
                    "pages": int(slides.get("pages") or 0),
                    "path": slide_paths.get(number, ""),
                    "url": str(slides.get("url") or ""),
                    "reading_workspace_id": collection_id,
                    "reading_material_id": slide_material,
                    "outline": [
                        {
                            "p": int(outline.get("p") or 0),
                            "title": str(outline.get("title") or ""),
                            "section": str(outline.get("section") or ""),
                        }
                        for outline in (row.get("outline") or [])
                        if isinstance(outline, dict)
                    ],
                },
                "readings": readings,
                "concepts": lecture_concepts,
                "checks": [
                    {
                        "id": str(check.get("id") or f"check-{index}"),
                        "label": str(check.get("text") or check.get("label") or ""),
                        "done": bool(check.get("done")),
                    }
                    for index, check in enumerate(row.get("checks") or [])
                    if isinstance(check, dict)
                ],
                "mastery_topic_id": matching.mastery.get(number, ""),
                "practice_category_id": matching.practice.get(number),
                "quiz_count": quiz_by_lecture.get(number, int(row.get("quizCount") or 0)),
                "notebook_id": matching.notebook,
            }
        )

    return {
        "schema_version": 1,
        "slug": slug,
        "name": str(meta.get("name") or described.get("name") or ""),
        "title": str(meta.get("title") or described.get("title") or ""),
        "semester": str(meta.get("semester") or described.get("semester") or ""),
        "updated_at": str(meta.get("generatedAt") or meta.get("updatedAt") or now_iso()),
        "course_url": str(described.get("url") or ""),
        "source_dir": str(source_dir),
        "source_roots": [container_courses_dir] if container_courses_dir else [],
        "modules": modules,
        "clusters": cluster_rows(course),
        "concepts": concept_rows(course),
        "lectures": lectures,
    }


def _video(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict) or not value.get("url"):
        return None
    return {
        "url": str(value.get("url") or ""),
        "label": str(value.get("label") or ""),
        "seconds": int(value.get("seconds") or 0),
        "title": str(value.get("title") or ""),
    }


# --------------------------------------------------------------------------- #
# personal sync -> course_progress.json
# --------------------------------------------------------------------------- #


def source_paper_ids(course: dict[str, Any]) -> dict[str, str]:
    """Source reading id -> the id the course map uses for the same paper."""
    out: dict[str, str] = {}
    for row in course.get("lectures") or []:
        for reading in row.get("readings") or []:
            if not isinstance(reading, dict):
                continue
            legacy = str(reading.get("id") or "")
            current = str(reading.get("sha") or legacy or "")
            if legacy and current:
                out[legacy] = current
    return out


def build_progress(course: dict[str, Any], personal: dict[str, Any]) -> dict[str, Any]:
    lecture_rows = personal.get("lectures") or {}
    paper_rows = personal.get("papers") or {}
    mapping = source_paper_ids(course)
    lectures: dict[str, Any] = {}
    for key, row in lecture_rows.items():
        if not isinstance(row, dict):
            continue
        number = int(key)
        if not any(int(item.get("n") or 0) == number for item in course.get("lectures") or []):
            continue
        lectures[str(number)] = {
            "status": STATUS_FROM_SYNC.get(str(row.get("status") or "").lower(), "new"),
            "watched": bool(row.get("watched")),
            "slides": bool(row.get("slides")),
            "notes": bool(row.get("notes")),
            "updated_at": now_iso(),
        }
    papers: dict[str, Any] = {}
    for key, row in paper_rows.items():
        if not isinstance(row, dict):
            continue
        paper_id = mapping.get(str(key), str(key))
        rating = row.get("rating")
        papers[paper_id] = {
            "status": PAPER_STATUS_FROM_SYNC.get(str(row.get("status") or "").lower(), "unread"),
            # A rating outside 0..5 is not a strong opinion, it is a bug in the
            # source; inventing five stars would put it on the wrong paper.
            "rating": int(rating) if isinstance(rating, (int, float)) and 0 <= rating <= 5 else 0,
            "updated_at": now_iso(),
        }
    return {
        "schema_version": 1,
        "updated_at": now_iso(),
        "lectures": dict(sorted(lectures.items(), key=lambda item: int(item[0]))),
        "papers": dict(sorted(papers.items())),
        "concepts": concept_levels(course, personal),
    }


def concept_levels(course: dict[str, Any], personal: dict[str, Any]) -> dict[str, Any]:
    """Concept mastery from the sync snapshot, keyed by the concept's own id.

    Only concepts the course actually has, and only a level on the 0..3
    ladder: a four-level state from a newer client must not silently become
    "能用" on this one.
    """
    known = {
        str(row.get("id"))
        for row in (course.get("concepts") or [])
        if isinstance(row, dict) and row.get("id")
    }
    out: dict[str, Any] = {}
    for key, row in (personal.get("concepts") or {}).items():
        if not isinstance(row, dict) or str(key) not in known:
            continue
        level = row.get("level")
        if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 3:
            continue
        out[str(key)] = {"level": level, "updated_at": now_iso()}
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------- #
# reporting
# --------------------------------------------------------------------------- #


def count_readings(course_map: dict[str, Any]) -> tuple[int, int]:
    """Every reading, and how many of them are openable in Immersive Reading."""
    readings = [row for lecture in course_map["lectures"] for row in lecture["readings"]]
    matched = [row for row in readings if row["reading_material_id"]]
    return len(readings), len(matched)


@dataclass
class Row:
    slug: str
    space: str
    name: str
    lectures: int = 0
    slide_pages: int = 0
    slide_pdfs: int = 0
    slides_in_reading: int = 0
    mastery: int = 0
    collections: int = 0
    readings: int = 0
    reading_matched: int = 0
    practice: int = 0
    notebook: str = "—"
    clusters: int = 0
    concepts: int = 0
    pre_edges: int = 0
    vs_edges: int = 0
    synced_levels: int = 0
    note: str = ""


HEADERS = [
    ("course", 27),
    ("space", 40),
    ("id", 32),
    ("L", 3),
    ("pages", 5),
    ("slidePdf", 8),
    ("slideInRead", 11),
    ("mastery", 7),
    ("coll", 4),
    ("readings", 8),
    ("inRead", 6),
    ("quiz", 4),
    ("notebook", 8),
]

CONCEPT_HEADERS = [
    ("course", 27),
    ("space", 40),
    ("clusters", 8),
    ("concepts", 8),
    ("preEdges", 8),
    ("vsEdges", 7),
    ("syncedLevels", 12),
]


def print_table(rows: list[Row], headers: list[tuple[str, int]] = HEADERS) -> None:
    def line(values: Iterable[str], width: int) -> str:
        return " ".join(
            value.ljust(size)[:size] for value, (_, size) in zip(values, headers)
        ).rstrip()

    print(line([label for label, _ in headers], 0))
    print(line(["-" * size for _, size in headers], 0))
    for row in rows:
        print(
            line(
                [
                    row.slug,
                    row.name,
                    row.space,
                    str(row.lectures),
                    str(row.slide_pages),
                    str(row.slide_pdfs),
                    f"{row.slides_in_reading}/{row.lectures}",
                    f"{row.mastery}/{row.lectures}",
                    str(row.collections),
                    str(row.readings),
                    f"{row.reading_matched}/{row.readings}",
                    str(row.practice),
                    row.notebook or "—",
                ],
                0,
            )
        )


def print_concept_table(rows: list[Row]) -> None:
    def line(values: Iterable[str]) -> str:
        return " ".join(
            value.ljust(size)[:size] for value, (_, size) in zip(values, CONCEPT_HEADERS)
        ).rstrip()

    print(line([label for label, _ in CONCEPT_HEADERS]))
    print(line(["-" * size for _, size in CONCEPT_HEADERS]))
    for row in rows:
        print(
            line(
                [
                    row.slug,
                    row.name,
                    str(row.clusters),
                    str(row.concepts),
                    str(row.pre_edges),
                    str(row.vs_edges),
                    str(row.synced_levels),
                ]
            )
        )


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--source-dir", default=DEFAULT_SOURCE_DIR)
    parser.add_argument(
        "--source-root", default=None, help="checkout the slide paths are relative to"
    )
    parser.add_argument("--data-root", default=DEFAULT_DATA_ROOT)
    parser.add_argument("--sync-file", default=DEFAULT_SYNC_FILE)
    parser.add_argument("--container-data-root", default=DEFAULT_CONTAINER_ROOT)
    parser.add_argument("--only", default="", help="comma separated course slugs")
    parser.add_argument("--space", action="append", default=[], metavar="SLUG=WS_ID")
    parser.add_argument("--overwrite-progress", action="store_true")
    parser.add_argument(
        "--no-slides", action="store_true", help="do not copy slide PDFs into the Space"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report only (default)")
    mode.add_argument("--apply", action="store_true", help="write course_map.json and progress")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    apply_changes = bool(args.apply)
    if not args.source_dir:
        print("error: pass --source-dir (or set STUDY_SPACE_DATA_DIR)")
        return 2
    if not args.data_root:
        print("error: pass --data-root (or set DEEPTUTOR_DATA_ROOT)")
        return 2
    source_dir = Path(args.source_dir)
    data_root = Path(args.data_root)
    source_root = Path(args.source_root) if args.source_root else source_dir.parents[2]
    container_root = str(args.container_data_root or "").rstrip("/")

    if not source_dir.is_dir():
        print(f"error: source dir not found: {source_dir}")
        return 2
    if not data_root.is_dir():
        print(f"error: data root not found: {data_root}")
        return 2

    personal = {}
    sync_file = Path(args.sync_file) if args.sync_file else None
    if sync_file and sync_file.is_file():
        personal = json.loads(sync_file.read_text(encoding="utf-8"))
    elif sync_file:
        print(f"note: sync file not found, progress will not be seeded: {sync_file}")

    spaces = read_spaces(data_root, container_root)
    overrides = {}
    for pair in args.space:
        slug, _, workspace_id = pair.partition("=")
        if slug and workspace_id:
            overrides[slug.strip()] = workspace_id.strip()

    wanted = {slug.strip() for slug in args.only.split(",") if slug.strip()}
    warnings: list[str] = []
    rows: list[Row] = []
    written: list[str] = []
    conflicts: list[str] = []

    for slug, path in discover_courses(source_dir):
        if wanted and slug not in wanted:
            continue
        course = load_course_bundle(path)
        name = course_name(course)
        space = None
        if slug in overrides:
            space = next((s for s in spaces if s.workspace_id == overrides[slug]), None)
        space = space or match_space(spaces, name)
        if space is None:
            rows.append(Row(slug=slug, space="—", name=name, note="no matching Space"))
            continue

        matching = Matching(
            mastery=mastery_topics(space.data_dir, warnings),
            reading=reading_index(space.data_dir, warnings),
            practice=practice_categories(space.data_dir, warnings),
            notebook=notebook_id(space.data_dir, space.display_name, warnings),
        )
        plans = (
            []
            if args.no_slides
            else slide_plan(course, source_root, space.courses_dir, container_root)
        )
        slide_paths: dict[int, str] = {}
        for index, (source, destination) in enumerate(plans):
            container_path = (
                f"{container_root}/user/workspaces/{space.workspace_id}"
                "/.deeptutor/data/user/workspace/courses/slides"
                f"/{destination.name}"
                if container_root and space.kind == "workspace"
                else str(destination)
            )
            lecture_number = int(destination.stem.lstrip("L") or 0)
            slide_paths[lecture_number] = container_path

        courses_dir_container = (
            f"{container_root}/user/workspaces/{space.workspace_id}"
            "/.deeptutor/data/user/workspace/courses"
            if container_root and space.kind == "workspace"
            else str(space.courses_dir)
        )
        course_map = build_course_map(
            slug,
            course,
            matching,
            source_dir,
            source_root,
            courses_dir_container,
            slide_paths,
        )
        readings_total, readings_matched = count_readings(course_map)
        slides_in_reading = sum(
            1 for lecture in course_map["lectures"] if lecture["slides"]["reading_material_id"]
        )
        row = Row(
            slug=slug,
            space=space.workspace_id,
            name=space.display_name,
            lectures=len(course_map["lectures"]),
            slide_pages=sum(lecture["slides"]["pages"] for lecture in course_map["lectures"]),
            slide_pdfs=len(plans),
            slides_in_reading=slides_in_reading,
            mastery=sum(1 for lecture in course_map["lectures"] if lecture["mastery_topic_id"]),
            collections=len(matching.reading.collections),
            readings=readings_total,
            reading_matched=readings_matched,
            practice=len(matching.practice),
            notebook=matching.notebook,
            clusters=len(course_map["clusters"]),
            concepts=len(course_map["concepts"]),
        )
        row.pre_edges, row.vs_edges = graph_edges(course_map)
        rows.append(row)

        progress = build_progress(course, (personal.get("courses") or {}).get(slug) or {})
        row.synced_levels = len(progress["concepts"])
        course_progress_path = space.courses_dir / "course_progress.json"
        if not apply_changes:
            continue

        space.courses_dir.mkdir(parents=True, exist_ok=True)
        (space.courses_dir / "course_map.json").write_text(
            json.dumps(course_map, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        written.append(str(space.courses_dir / "course_map.json"))
        if args.overwrite_progress or not course_progress_path.exists():
            course_progress_path.write_text(
                json.dumps(progress, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
            )
            written.append(str(course_progress_path))
        else:
            conflicts.append(str(course_progress_path))
        for source, destination in plans:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.is_file() and destination.stat().st_size == source.stat().st_size:
                continue
            shutil.copyfile(source, destination)
            written.append(str(destination))

    print()
    print_table(rows)
    total_pages = sum(row.slide_pages for row in rows)
    total_readings = sum(row.readings for row in rows)
    matched_readings = sum(row.reading_matched for row in rows)
    print()
    print(
        f"totals: {len(rows)} course(s) · {sum(row.lectures for row in rows)} lectures · "
        f"{total_pages} slide pages · {sum(row.slide_pdfs for row in rows)} slide PDFs · "
        f"{sum(row.mastery for row in rows)} mastery topics · "
        f"{matched_readings}/{total_readings} readings openable in Immersive Reading"
    )
    print()
    print_concept_table(rows)
    print(
        f"concept graph: {sum(row.clusters for row in rows)} clusters · "
        f"{sum(row.concepts for row in rows)} concepts · "
        f"{sum(row.pre_edges for row in rows)} pre edges · "
        f"{sum(row.vs_edges for row in rows)} vs edges · "
        f"{sum(row.synced_levels for row in rows)} mastery levels seeded"
    )
    for row in rows:
        if row.note:
            print(f"note: {row.slug}: {row.note}")
    for warning in warnings:
        print(f"warning: {warning}")

    if not apply_changes:
        print()
        print("dry run — nothing written. Re-run with --apply to import.")
        return 0

    print()
    print(f"wrote {len(written)} file(s)")
    for path in written[:12]:
        print(f"  {path}")
    if len(written) > 12:
        print(f"  … {len(written) - 12} more")
    if conflicts:
        print("kept existing learner progress (use --overwrite-progress to replace):")
        for path in conflicts:
            print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
