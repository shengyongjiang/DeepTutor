"""Course map storage and view builders.

``course/*`` is a standalone, read-only-per-Space feature: an importer writes
one ``course_map.json`` per Space and the API merges the learner's
``course_progress.json`` on top of it.
"""

from .models import (
    CourseLecture,
    CourseMap,
    CourseProgress,
    CourseReading,
    LectureProgress,
    LectureProgressUpdate,
    PaperProgress,
    PaperProgressUpdate,
)
from .store import (
    COURSE_MAP_FILENAME,
    COURSE_PROGRESS_FILENAME,
    CourseMapStore,
    course_map_dir,
    course_map_path,
    course_progress_path,
    get_course_map_store,
)
from .view import (
    course_stats,
    lecture_payload,
    lecture_summary,
    overview,
    paper_stats,
    progress_stats,
)

__all__ = [
    "COURSE_MAP_FILENAME",
    "COURSE_PROGRESS_FILENAME",
    "CourseLecture",
    "CourseMap",
    "CourseMapStore",
    "CourseProgress",
    "CourseReading",
    "LectureProgress",
    "LectureProgressUpdate",
    "PaperProgress",
    "PaperProgressUpdate",
    "course_map_dir",
    "course_map_path",
    "course_progress_path",
    "course_stats",
    "get_course_map_store",
    "lecture_payload",
    "lecture_summary",
    "overview",
    "paper_stats",
    "progress_stats",
]
