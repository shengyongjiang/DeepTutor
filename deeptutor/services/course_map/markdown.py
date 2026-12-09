"""The Markdown export of one Space's course, as the API serves it.

``scripts/course_md_export.py`` renders ``course_map.json`` into ``courses/md/``
— an index, one file per lecture and a concept table — so the pages can render
text instead of hand-written JSX and the same files open in any editor. This
module is the only reader: it lists the files and returns one file's text, and
nothing outside that directory is reachable from it.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

from .store import CourseMapStore

COURSE_MD_DIRNAME = "md"

_LECTURE_FILE = re.compile(r"^lectures/(\d{2,})\.md$")


def course_md_dir(store: CourseMapStore) -> Path:
    """The Markdown root of this Space's course (never created just to read)."""
    return store.directory / COURSE_MD_DIRNAME


def _title_of(path: Path) -> str:
    """A file's title: its frontmatter ``title``, else its first heading."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, _, value = line.partition(":")
            if key.strip() != "title":
                continue
            value = value.strip()
            if value.startswith('"'):
                try:
                    return str(json.loads(value))
                except ValueError:
                    return value.strip('"')
            return value
    for line in lines:
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def _kind_of(relative: str) -> tuple[str, int | None]:
    """``(kind, lecture)`` — the shape the file list and the router use."""
    if relative == "index.md":
        return "outline", None
    if relative == "concepts.md":
        return "concepts", None
    match = _LECTURE_FILE.match(relative)
    if match:
        return "lecture", int(match.group(1))
    return "doc", None


def md_listing(root: Path) -> list[dict[str, object]]:
    """Every Markdown file under *root*, outline first, then lectures in order.

    A Space that has a course but no export answers ``[]``: the page can then
    offer to export instead of failing, and an ordinary Space is unaffected.
    """
    if not root.is_dir():
        return []
    rows: list[tuple[tuple[int, int, str], dict[str, object]]] = []
    for path in root.rglob("*.md"):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:  # pragma: no cover - rglob cannot leave root
            continue
        kind, lecture = _kind_of(relative)
        order = {"outline": 0, "lecture": 1, "concepts": 2}.get(kind, 3)
        rows.append(
            (
                (order, lecture or 0, relative),
                {
                    "path": relative,
                    "title": _title_of(path),
                    "kind": kind,
                    "lecture": lecture,
                },
            )
        )
    return [row for _, row in sorted(rows, key=lambda item: item[0])]


def md_file(root: Path, relative: str) -> Path | None:
    """Resolve *relative* to a Markdown file that stays inside *root*.

    The route takes this from the query string, so ``..``, an absolute path or
    a symlink pointing out of the export must all fail here — the check runs on
    the resolved path, which is what the filesystem will actually read.
    """
    cleaned = (relative or "").strip()
    if not cleaned or "\x00" in cleaned or "\\" in cleaned:
        return None
    candidate_relative = cleaned.lstrip("/")
    if cleaned.startswith("/") or Path(cleaned).is_absolute():
        return None
    if any(part == ".." for part in Path(candidate_relative).parts):
        return None
    if not candidate_relative.endswith(".md"):
        return None
    try:
        base = root.resolve()
        candidate = (base / candidate_relative).resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    if candidate == base or not candidate.is_relative_to(base):
        return None
    return candidate if candidate.is_file() else None


__all__ = [
    "COURSE_MD_DIRNAME",
    "course_md_dir",
    "md_file",
    "md_listing",
]
