"""Per-workspace storage for the course map and its learner progress.

The course structure is imported once per Space and read-only afterwards; the
progress file is the learner's. Both live in the workspace feature directory
``courses/`` so switching Spaces switches courses, and so a Space that has no
course map simply has no directory.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import threading

from deeptutor.services.course_map.content import (
    hydrate_course_document,
    is_split_document,
)
from deeptutor.services.course_map.models import (
    ConceptProgress,
    ConceptProgressUpdate,
    CourseMap,
    CourseProgress,
    LectureProgress,
    LectureProgressUpdate,
    PaperProgress,
    PaperProgressUpdate,
)
from deeptutor.services.file_io import atomic_write_json, read_text
from deeptutor.services.path_service import get_path_service
from deeptutor.utils.secret_files import ensure_private_directory

logger = logging.getLogger(__name__)

COURSE_MAP_FILENAME = "course_map.json"
COURSE_PROGRESS_FILENAME = "course_progress.json"

# Read-modify-write of one small JSON document. The API runs in one process, so
# one lock per feature directory is enough to keep two PATCHes from dropping
# each other's change; a torn write is impossible because the file is replaced
# atomically.
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(directory: Path) -> threading.Lock:
    key = str(directory)
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def course_map_dir() -> Path:
    """The active Space's course directory (never created just to read it)."""
    return get_path_service().get_workspace_dir() / "courses"


def course_map_path() -> Path:
    return course_map_dir() / COURSE_MAP_FILENAME


def course_progress_path() -> Path:
    return course_map_dir() / COURSE_PROGRESS_FILENAME


class CourseMapStore:
    """Reader/writer for one Space's course map and progress files."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or course_map_dir()

    # -- documents ---------------------------------------------------------

    @property
    def map_path(self) -> Path:
        return self.directory / COURSE_MAP_FILENAME

    @property
    def progress_path(self) -> Path:
        return self.directory / COURSE_PROGRESS_FILENAME

    def course_map(self) -> CourseMap | None:
        """The imported course, or ``None`` when this Space has none.

        An unreadable file is logged and treated as unconfigured rather than
        raising: the sidebar asks every Space, and one bad import must not make
        the whole workspace look broken.
        """
        if not self.map_path.is_file():
            return None
        try:
            document = json.loads(read_text(self.map_path))
            if is_split_document(document):
                document = hydrate_course_document(document, self.directory / "md")
            return CourseMap.model_validate(document)
        except (OSError, ValueError) as exc:
            logger.warning("Ignoring unreadable course map %s: %s", self.map_path, exc)
            return None

    def raw_progress(self) -> dict:
        if not self.progress_path.is_file():
            return {}
        try:
            document = CourseProgress.model_validate_json(read_text(self.progress_path))
        except (OSError, ValueError) as exc:
            logger.warning("Ignoring unreadable course progress %s: %s", self.progress_path, exc)
            return {}
        return document.model_dump()

    def progress(self) -> CourseProgress:
        return CourseProgress.model_validate(self.raw_progress())

    # -- mutations ---------------------------------------------------------

    def _write_progress(self, document: dict) -> None:
        ensure_private_directory(self.directory)
        document["schema_version"] = int(document.get("schema_version") or 1)
        document["updated_at"] = now_iso()
        atomic_write_json(self.progress_path, document)

    def update_lecture(self, number: int, patch: LectureProgressUpdate) -> LectureProgress:
        """Merge one lecture's status/flags into the progress document."""
        with _lock_for(self.directory):
            document = self.raw_progress()
            lectures = document.setdefault("lectures", {})
            current = LectureProgress.model_validate(lectures.get(str(number)) or {})
            changes = patch.model_dump(exclude_none=True)
            updated = current.model_copy(update={**changes, "updated_at": now_iso()})
            lectures[str(number)] = updated.model_dump()
            self._write_progress(document)
            return updated

    def update_paper(self, paper_id: str, patch: PaperProgressUpdate) -> PaperProgress:
        with _lock_for(self.directory):
            document = self.raw_progress()
            papers = document.setdefault("papers", {})
            current = PaperProgress.model_validate(papers.get(paper_id) or {})
            changes = patch.model_dump(exclude_none=True)
            updated = current.model_copy(update={**changes, "updated_at": now_iso()})
            papers[paper_id] = updated.model_dump()
            self._write_progress(document)
            return updated

    def update_concept(self, concept_id: str, patch: ConceptProgressUpdate) -> ConceptProgress:
        """Set one concept's mastery level, leaving the rest of the document alone."""
        with _lock_for(self.directory):
            document = self.raw_progress()
            concepts = document.setdefault("concepts", {})
            current = ConceptProgress.model_validate(concepts.get(concept_id) or {})
            updated = current.model_copy(update={"level": patch.level, "updated_at": now_iso()})
            concepts[concept_id] = updated.model_dump()
            self._write_progress(document)
            return updated


def get_course_map_store() -> CourseMapStore:
    return CourseMapStore()


__all__ = [
    "COURSE_MAP_FILENAME",
    "COURSE_PROGRESS_FILENAME",
    "CourseMapStore",
    "course_map_dir",
    "course_map_path",
    "course_progress_path",
    "get_course_map_store",
    "now_iso",
]
