"""Course map storage and view builders.

``course/*`` is a standalone, read-only-per-Space feature: an importer writes
one ``course_map.json`` per Space and the API merges the learner's
``course_progress.json`` on top of it.
"""

from .files import confined_file, lecture_slides_file
from .markdown import COURSE_MD_DIRNAME, course_md_dir, md_file, md_listing
from .models import (
    CONCEPT_LEVELS,
    ConceptCluster,
    ConceptProgress,
    ConceptProgressUpdate,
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
    cluster_rows,
    concept_graph,
    concept_nodes,
    course_stats,
    graph_stats,
    lecture_payload,
    lecture_summary,
    overview,
    paper_stats,
    progress_stats,
)

__all__ = [
    "CONCEPT_LEVELS",
    "COURSE_MAP_FILENAME",
    "COURSE_MD_DIRNAME",
    "COURSE_PROGRESS_FILENAME",
    "ConceptCluster",
    "ConceptProgress",
    "ConceptProgressUpdate",
    "CourseLecture",
    "CourseMap",
    "CourseMapStore",
    "CourseProgress",
    "CourseReading",
    "LectureProgress",
    "LectureProgressUpdate",
    "PaperProgress",
    "PaperProgressUpdate",
    "cluster_rows",
    "concept_graph",
    "concept_nodes",
    "confined_file",
    "course_map_dir",
    "course_map_path",
    "course_md_dir",
    "course_progress_path",
    "confined_file",
    "md_file",
    "md_listing",
    "course_stats",
    "get_course_map_store",
    "graph_stats",
    "lecture_payload",
    "lecture_slides_file",
    "lecture_summary",
    "overview",
    "paper_stats",
    "progress_stats",
]
