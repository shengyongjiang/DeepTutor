"""The Markdown export of one Space's course, as the API serves and edits it.

``scripts/course_md_export.py`` renders ``course_map.json`` into ``courses/md/``
— an index, one file per lecture and a concept table — so the pages can render
text instead of hand-written JSX and the same files open in any editor. This
module is the only reader/writer: every path is confined to that directory, and
files can be locked through a small sidecar so the exporter leaves them alone.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
from typing import Any

from deeptutor.services.file_io import atomic_write_json, atomic_write_text, read_text

from .store import CourseMapStore

COURSE_MD_DIRNAME = "md"
MARKDOWN_LOCKS_FILENAME = ".locks.json"
MAX_MARKDOWN_BYTES = 2 * 1024 * 1024

_LECTURE_FILE = re.compile(r"^lectures/(\d{2,})\.md$")

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(root: Path) -> threading.Lock:
    key = str(root)
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MarkdownError(Exception):
    """A rejected Markdown request; the router maps ``status`` to HTTP."""

    status = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class MarkdownPathError(MarkdownError):
    status = 400


class MarkdownNotFoundError(MarkdownError):
    status = 404


class MarkdownTooLargeError(MarkdownError):
    status = 413


class MarkdownLockedError(MarkdownError):
    status = 409


class MarkdownConflictError(MarkdownError):
    status = 409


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


def _mtime_seconds(stat: os.stat_result) -> float:
    """Epoch seconds at microsecond resolution, safe in JavaScript numbers."""
    return round(stat.st_mtime_ns / 1000) / 1_000_000


def _mtime_us(stat: os.stat_result) -> int:
    return int(round(stat.st_mtime_ns / 1000))


def _file_meta(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {
        "mtime": _mtime_seconds(stat),
        "size": stat.st_size,
    }


def _locks_path(root: Path) -> Path:
    return root / MARKDOWN_LOCKS_FILENAME


def read_markdown_locks(root: Path) -> dict[str, dict[str, Any]]:
    """The lock sidecar, tolerating a missing or damaged file."""
    path = _locks_path(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    # Accept both the current top-level map and a wrapped ``files`` object.
    wrapped = data.get("files")
    source = wrapped if isinstance(wrapped, dict) else data
    return {
        str(key): value
        for key, value in source.items()
        if isinstance(value, dict) and str(key).endswith(".md")
    }


def _write_locks(root: Path, locks: dict[str, dict[str, Any]]) -> None:
    atomic_write_json(_locks_path(root), dict(sorted(locks.items())))


def _is_locked(locks: dict[str, dict[str, Any]], relative: str) -> bool:
    entry = locks.get(relative)
    return bool(entry and entry.get("locked"))


def md_listing(root: Path) -> list[dict[str, object]]:
    """Every Markdown file under *root*, outline first, then lectures in order.

    A Space that has a course but no export answers ``[]``: the page can then
    offer to export instead of failing, and an ordinary Space is unaffected.
    """
    if not root.is_dir():
        return []
    locks = read_markdown_locks(root)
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
        try:
            meta = _file_meta(path)
        except OSError:
            continue
        rows.append(
            (
                (order, lecture or 0, relative),
                {
                    "path": relative,
                    "title": _title_of(path),
                    "kind": kind,
                    "lecture": lecture,
                    "locked": _is_locked(locks, relative),
                    **meta,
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


def md_document(root: Path, relative: str) -> tuple[Path, str, dict[str, Any]]:
    """Read one Markdown file plus its metadata, or raise a MarkdownError."""
    if not root.is_dir():
        raise MarkdownNotFoundError(f"No Markdown file {relative!r} in this course.")
    resolved = md_file(root, relative)
    if resolved is None:
        raise MarkdownNotFoundError(f"No Markdown file {relative!r} in this course.")
    try:
        canonical = resolved.relative_to(root.resolve()).as_posix()
        stat = resolved.stat()
        text = read_text(resolved)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise MarkdownNotFoundError(f"No Markdown file {relative!r} in this course.") from exc
    locks = read_markdown_locks(root)
    return resolved, text, {
        "path": canonical,
        "locked": _is_locked(locks, canonical),
        "mtime": _mtime_seconds(stat),
        "size": stat.st_size,
    }


def _resolve_md_target(root: Path, relative: str) -> tuple[Path, str]:
    """Resolve a writable Markdown path strictly inside *root*."""
    cleaned = (relative or "").strip()
    if not cleaned or "\x00" in cleaned or "\\" in cleaned:
        raise MarkdownPathError("Invalid Markdown path.")
    if cleaned.startswith("/") or Path(cleaned).is_absolute():
        raise MarkdownPathError("Absolute paths are not allowed.")
    if any(part == ".." for part in Path(cleaned).parts):
        raise MarkdownPathError("Parent directory traversal is not allowed.")
    if not cleaned.endswith(".md"):
        raise MarkdownPathError("Only .md files can be edited.")
    try:
        base = root.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise MarkdownPathError("The Markdown directory is not readable.") from exc
    if not base.is_dir():
        raise MarkdownNotFoundError("This workspace has no Markdown export.")
    # Walk the requested components without following symlinks: a link that
    # points back inside the export is still a file the editor never meant.
    cursor = base
    for part in Path(cleaned).parts:
        if part in ("", "."):
            continue
        cursor = cursor / part
        if cursor.is_symlink():
            raise MarkdownPathError("Symbolic links are not allowed.")
    try:
        candidate = cursor.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise MarkdownPathError("Invalid Markdown path.") from exc
    if candidate == base or not candidate.is_relative_to(base):
        raise MarkdownPathError("Path escapes the Markdown directory.")
    if candidate.suffix != ".md":
        raise MarkdownPathError("Only .md files can be edited.")
    if candidate.exists() and not candidate.is_file():
        raise MarkdownPathError("The Markdown path is not a file.")
    return candidate, candidate.relative_to(base).as_posix()


def write_markdown_file(
    root: Path,
    relative: str,
    content: str,
    *,
    base_mtime: float | None = None,
) -> dict[str, Any]:
    """Atomically replace one Markdown file, keeping ``<file>.bak``."""
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_MARKDOWN_BYTES:
        raise MarkdownTooLargeError(
            f"Markdown file exceeds the {MAX_MARKDOWN_BYTES // (1024 * 1024)} MiB limit."
        )
    with _lock_for(root):
        target, canonical = _resolve_md_target(root, relative)
        locks = read_markdown_locks(root)
        if _is_locked(locks, canonical):
            raise MarkdownLockedError("文件已锁定，请先解锁 (file is locked)")
        if target.exists():
            current = target.stat()
            if base_mtime is not None:
                expected_us = int(round(float(base_mtime) * 1_000_000))
                if expected_us != _mtime_us(current):
                    raise MarkdownConflictError("文件已被修改，请刷新")
            try:
                previous = read_text(target)
            except (OSError, UnicodeDecodeError):
                previous = None
            if previous is not None:
                atomic_write_text(target.with_name(target.name + ".bak"), previous)
        elif base_mtime is not None:
            raise MarkdownConflictError("文件已被修改，请刷新")
        try:
            atomic_write_text(target, content)
            stat = target.stat()
        except OSError as exc:
            raise MarkdownError("The Markdown file could not be written.") from exc
        return {
            "path": canonical,
            "locked": False,
            "mtime": _mtime_seconds(stat),
            "size": stat.st_size,
        }


def set_markdown_lock(
    root: Path,
    relative: str,
    locked: bool,
    *,
    locked_by: str | None = None,
) -> dict[str, Any]:
    """Lock or unlock one existing Markdown file in the sidecar."""
    with _lock_for(root):
        target, canonical = _resolve_md_target(root, relative)
        if not target.is_file():
            raise MarkdownNotFoundError(f"No Markdown file {relative!r} in this course.")
        locks = read_markdown_locks(root)
        if locked:
            entry = {
                "locked": True,
                "locked_at": _now_iso(),
                "locked_by": (locked_by or "user").strip() or "user",
            }
        else:
            entry = {"locked": False, "locked_at": None, "locked_by": None}
        locks[canonical] = entry
        try:
            _write_locks(root, locks)
            stat = target.stat()
        except OSError as exc:
            raise MarkdownError("The lock state could not be saved.") from exc
        return {
            "path": canonical,
            **entry,
            "mtime": _mtime_seconds(stat),
            "size": stat.st_size,
        }


__all__ = [
    "COURSE_MD_DIRNAME",
    "MARKDOWN_LOCKS_FILENAME",
    "MAX_MARKDOWN_BYTES",
    "MarkdownConflictError",
    "MarkdownError",
    "MarkdownLockedError",
    "MarkdownNotFoundError",
    "MarkdownPathError",
    "MarkdownTooLargeError",
    "course_md_dir",
    "md_document",
    "md_file",
    "md_listing",
    "read_markdown_locks",
    "set_markdown_lock",
    "write_markdown_file",
]
