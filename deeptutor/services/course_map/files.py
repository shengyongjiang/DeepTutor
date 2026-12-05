"""Where a lecture's source slide deck can actually be read from.

The course map records the path the importer saw, which is only useful while
that file is still reachable from the server. Serving a stored path verbatim
would be a path-traversal surface if the document is ever edited, so every
candidate is re-checked against the importer's recorded roots here — one
definition, used both to answer the PDF route and to tell the concept graph
whether the "original PDF" fallback can be offered at all.
"""

from __future__ import annotations

from pathlib import Path

from deeptutor.services.course_map.models import CourseLecture, CourseMap


def confined_file(path: str, roots: list[str]) -> Path | None:
    """Resolve *path* only when it stays inside one of the importer's roots."""
    if not path:
        return None
    try:
        candidate = Path(path).expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    for root in roots:
        if not root:
            continue
        try:
            base = Path(root).expanduser().resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        if candidate == base or candidate.is_relative_to(base):
            return candidate if candidate.is_file() else None
    return None


def lecture_slides_file(course: CourseMap, lecture: CourseLecture) -> Path | None:
    """The lecture's deck, when this server could serve it right now."""
    return confined_file(lecture.slides.path, course.source_roots)


__all__ = ["confined_file", "lecture_slides_file"]
