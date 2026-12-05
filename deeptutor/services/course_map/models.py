"""Course map content and learner progress, as stored per content workspace.

``course_map.json`` is produced by ``scripts/import_study_space_course_map.py``
and only ever read by this application afterwards. ``course_progress.json`` is
the learner's own state and is the only file the API writes.

Both files keep their unknown keys: the importer may add a field for one course
before the UI knows about it, and rewriting the document must not drop it, so
models declare extra keys allowed rather than forbidden.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

LectureStatus = Literal["new", "doing", "done", "blocked"]
PaperStatus = Literal["unread", "read", "reread", "skip"]

LECTURE_STATUSES: tuple[str, ...] = ("new", "doing", "done", "blocked")
PAPER_STATUSES: tuple[str, ...] = ("unread", "read", "reread", "skip")


class OutlineRow(BaseModel):
    """One slide page, with the section it belongs to in the deck."""

    model_config = ConfigDict(extra="allow")

    p: int
    title: str = ""
    section: str = ""


class LectureVideo(BaseModel):
    model_config = ConfigDict(extra="allow")

    url: str = ""
    label: str = ""
    seconds: int = 0
    title: str = ""


class LectureVideos(BaseModel):
    model_config = ConfigDict(extra="allow")

    youtube: str = ""
    en: LectureVideo | None = None
    zh: LectureVideo | None = None


class LectureSlides(BaseModel):
    model_config = ConfigDict(extra="allow")

    label: str = ""
    pages: int = 0
    path: str = ""
    url: str = ""
    reading_workspace_id: str = ""
    reading_material_id: str = ""
    outline: list[OutlineRow] = Field(default_factory=list)


class CourseReading(BaseModel):
    """A paper, assignment or reading list belonging to one lecture."""

    model_config = ConfigDict(extra="allow")

    id: str
    label: str = ""
    type: str = ""
    required: bool = True
    pages: int = 0
    url: str = ""
    path: str = ""
    reading_workspace_id: str = ""
    reading_material_id: str = ""
    note: str = ""


class CourseConcept(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str = ""
    zh: str = ""
    # ``def`` is a Python keyword, so the field is ``definition``; the importer
    # and the UI both read this name.
    definition: str = ""
    page: int = 0


class CourseCheck(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = ""
    label: str = ""
    done: bool = False


class CourseLecture(BaseModel):
    model_config = ConfigDict(extra="allow")

    n: int
    title: str = ""
    zh: str = ""
    module: str = ""
    date: str = ""
    videos: LectureVideos = Field(default_factory=LectureVideos)
    slides: LectureSlides = Field(default_factory=LectureSlides)
    readings: list[CourseReading] = Field(default_factory=list)
    concepts: list[CourseConcept] = Field(default_factory=list)
    checks: list[CourseCheck] = Field(default_factory=list)
    mastery_topic_id: str = ""
    practice_category_id: int | None = None
    quiz_count: int = 0
    notebook_id: str = ""


class CourseModule(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = ""
    name: str = ""
    name_en: str = ""
    lectures: list[int] = Field(default_factory=list)


class CourseMeta(BaseModel):
    model_config = ConfigDict(extra="allow")

    slug: str = ""
    name: str = ""
    title: str = ""
    semester: str = ""
    updated_at: str = ""
    course_url: str = ""


class CourseMap(BaseModel):
    """The whole read-only course structure imported into one Space."""

    model_config = ConfigDict(extra="allow")

    schema_version: int = 1
    slug: str = ""
    name: str = ""
    title: str = ""
    semester: str = ""
    updated_at: str = ""
    course_url: str = ""
    source_dir: str = ""
    source_roots: list[str] = Field(default_factory=list)
    modules: list[CourseModule] = Field(default_factory=list)
    lectures: list[CourseLecture] = Field(default_factory=list)


class LectureProgress(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: LectureStatus = "new"
    watched: bool = False
    slides: bool = False
    notes: bool = False
    updated_at: str = ""


class PaperProgress(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: PaperStatus = "unread"
    rating: int = 0
    updated_at: str = ""


class CourseProgress(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: int = 1
    updated_at: str = ""
    lectures: dict[str, LectureProgress] = Field(default_factory=dict)
    papers: dict[str, PaperProgress] = Field(default_factory=dict)


class LectureProgressUpdate(BaseModel):
    """Every field optional: the UI sends only what the learner just changed."""

    model_config = ConfigDict(extra="forbid")

    status: LectureStatus | None = None
    watched: bool | None = None
    slides: bool | None = None
    notes: bool | None = None


class PaperProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: PaperStatus | None = None
    rating: int | None = Field(default=None, ge=0, le=5)


__all__ = [
    "LECTURE_STATUSES",
    "PAPER_STATUSES",
    "CourseCheck",
    "CourseConcept",
    "CourseLecture",
    "CourseMap",
    "CourseMeta",
    "CourseModule",
    "CourseProgress",
    "CourseReading",
    "LectureProgress",
    "LectureProgressUpdate",
    "LectureSlides",
    "LectureStatus",
    "LectureVideo",
    "LectureVideos",
    "OutlineRow",
    "PaperProgress",
    "PaperProgressUpdate",
    "PaperStatus",
]
