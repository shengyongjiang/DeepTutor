"""Course map content and learner progress, as stored per content workspace.

``course_map.json`` is produced by ``scripts/import_study_space_course_map.py``
and only ever read by this application afterwards. ``course_progress.json`` is
the learner's own state and is the only file the API writes.

Both files keep their unknown keys: the importer may add a field for one course
before the UI knows about it, and rewriting the document must not drop it, so
models declare extra keys allowed rather than forbidden.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LectureStatus = Literal["new", "doing", "done", "blocked"]
PaperStatus = Literal["unread", "read", "reread", "skip"]

LECTURE_STATUSES: tuple[str, ...] = ("new", "doing", "done", "blocked")
PAPER_STATUSES: tuple[str, ...] = ("unread", "read", "reread", "skip")

#: A concept's mastery ladder: 未学 / 见过 / 能讲 / 能用.
CONCEPT_LEVELS: tuple[int, ...] = (0, 1, 2, 3)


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


class ConceptCluster(BaseModel):
    """One band of the concept graph: a colour, a name, and its place in order."""

    model_config = ConfigDict(extra="allow")

    zh: str = ""
    en: str = ""
    color: str = ""
    order: int = 0


class CourseConcept(BaseModel):
    """One concept, plus the graph edges that connect it to its neighbours.

    The same model describes the course-wide ``concepts`` list and the shorter
    per-lecture rows; a field a course does not fill in stays empty, so reading
    a course map written before the graph existed stays valid.
    """

    model_config = ConfigDict(extra="allow")

    id: str
    name: str = ""
    zh: str = ""
    en: str = ""
    cluster: str = ""
    cluster_zh: str = ""
    lecture: int = 0
    pages: list[int] = Field(default_factory=list)
    # ``def`` is a Python keyword, so the field is ``definition``; the importer
    # and the UI both read this name.
    definition: str = ""
    why: str = ""
    #: Concept ids this one needs first, and the ones it is easily confused with.
    pre: list[str] = Field(default_factory=list)
    vs: list[str] = Field(default_factory=list)
    #: The first page of ``pages``, kept for the lecture hub's jump link.
    page: int = 0

    @field_validator("pages", mode="before")
    @classmethod
    def _flatten_pages(cls, value: Any) -> Any:
        """Accept the source bundle's ``[{p, score}]`` rows as well as ints."""
        if not isinstance(value, list):
            return []
        out: list[int] = []
        for row in value:
            page = row.get("p") if isinstance(row, dict) else row
            if isinstance(page, bool) or not isinstance(page, int):
                continue
            if page > 0 and page not in out:
                out.append(page)
        return out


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
    #: The concept graph: cluster bands, then every concept with its edges.
    clusters: dict[str, ConceptCluster] = Field(default_factory=dict)
    concepts: list[CourseConcept] = Field(default_factory=list)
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


class ConceptProgress(BaseModel):
    """One concept's place on the mastery ladder, as stored.

    The level is clamped rather than rejected on read: a hand-edited or
    foreign ``course_progress.json`` holding a four-level ladder must cost this
    one concept its level, never the whole document its lecture progress.
    """

    model_config = ConfigDict(extra="allow")

    level: int = 0
    updated_at: str = ""

    @field_validator("level", mode="before")
    @classmethod
    def _clamp_level(cls, value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return 0
        return min(3, max(0, int(value)))


class CourseProgress(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: int = 1
    updated_at: str = ""
    lectures: dict[str, LectureProgress] = Field(default_factory=dict)
    papers: dict[str, PaperProgress] = Field(default_factory=dict)
    concepts: dict[str, ConceptProgress] = Field(default_factory=dict)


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


class ConceptProgressUpdate(BaseModel):
    """The mastery ladder is the whole state, so the level is required."""

    model_config = ConfigDict(extra="forbid")

    level: int = Field(ge=0, le=3)


class MarkdownUpdate(BaseModel):
    """A full-document save; ``base_mtime`` rejects a stale editor tab."""

    model_config = ConfigDict(extra="forbid")

    path: str
    content: str
    base_mtime: float | None = None


class MarkdownLockUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    locked: bool
    locked_by: str | None = None


__all__ = [
    "CONCEPT_LEVELS",
    "LECTURE_STATUSES",
    "PAPER_STATUSES",
    "ConceptCluster",
    "ConceptProgress",
    "ConceptProgressUpdate",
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
    "MarkdownLockUpdate",
    "MarkdownUpdate",
    "LectureVideos",
    "OutlineRow",
    "PaperProgress",
    "PaperProgressUpdate",
    "PaperStatus",
]
