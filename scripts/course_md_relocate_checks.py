#!/usr/bin/env python3
"""Move each lecture Markdown's ``## 学习检查`` section near the top.

New exports place the checklist right after the navigation line and before
``## 本讲概览``. Existing lecture pages keep the section at the end, so this
one-shot migration moves it while leaving every other byte alone. It is
idempotent: a page whose checklist is already in place is left untouched, and
the original bytes are kept beside a modified page as
``<file>.pre-relocate.bak`` without overwriting an earlier backup.

    python3 scripts/course_md_relocate_checks.py --data-root data --dry-run
    python3 scripts/course_md_relocate_checks.py --data-root data
    python3 scripts/course_md_relocate_checks.py --data-root data --workspace ws_demo
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
for entry in (str(SCRIPT_DIR), str(REPO_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import course_md_export as exporter  # noqa: E402

BACKUP_SUFFIX = ".pre-relocate.bak"
CHECKS_HEADING = "学习检查"
OVERVIEW_HEADING = "本讲概览"
_HEADING = re.compile(r"^##\s+(.+?)\s*$")


def _heading(line: str) -> str | None:
    match = _HEADING.match(line.rstrip("\r\n"))
    return match.group(1).strip() if match else None


def _atomic_write_bytes(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, mode)
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def ensure_backup(path: Path) -> bool:
    """Copy *path* to ``<name>.pre-relocate.bak`` unless that backup exists."""
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    if backup.exists():
        return False
    mode = path.stat().st_mode & 0o777
    _atomic_write_bytes(backup, path.read_bytes(), mode)
    return True


def relocate_text(text: str) -> tuple[str, str]:
    """Return ``(status, text)`` for one lecture Markdown file.

    Status is ``moved`` when the checklist changed position, ``already`` when
    it is already after the navigation line and before ``## 本讲概览``,
    ``absent`` when the file has no checklist section, and ``no-overview`` when
    the target heading is missing.
    """
    lines = text.splitlines(keepends=True)
    headings = [_heading(line) for line in lines]
    try:
        start = headings.index(CHECKS_HEADING)
    except ValueError:
        return "absent", text
    try:
        overview = headings.index(OVERVIEW_HEADING)
    except ValueError:
        return "no-overview", text

    next_heading = next(
        (index for index in range(start + 1, len(lines)) if headings[index] is not None),
        None,
    )
    nav = next(
        (
            index
            for index, line in enumerate(lines[:overview])
            if "../index.md" in line
        ),
        None,
    )
    if nav is not None and nav < start < overview and next_heading == overview:
        return "already", text
    if nav is None and start < overview and next_heading == overview:
        return "already", text

    section_end = next_heading if next_heading is not None else len(lines)
    content_end = section_end
    while content_end > start + 1 and not lines[content_end - 1].strip():
        content_end -= 1
    section_lines = lines[start:content_end]
    if section_lines and not section_lines[-1].endswith(("\n", "\r")):
        section_lines[-1] += "\n"

    if next_heading is None:
        remove_start = start - 1 if start > 0 and not lines[start - 1].strip() else start
        remove_end = len(lines)
    else:
        # Drop one trailing blank line as the section's separator; the blank
        # line before the section stays behind to separate its neighbours.
        remove_start = start
        remove_end = content_end + 1 if content_end < next_heading else content_end

    remaining = lines[:remove_start] + lines[remove_end:]
    remaining_headings = [_heading(line) for line in remaining]
    target = remaining_headings.index(OVERVIEW_HEADING)
    newline = "\r\n" if lines[overview].endswith("\r\n") else "\n"
    insert: list[str] = []
    if target > 0 and remaining[target - 1].strip():
        insert.append(newline)
    insert.extend(section_lines)
    insert.append(newline)
    updated = "".join(remaining[:target] + insert + remaining[target:])
    if updated == text:
        return "already", text
    return "moved", updated


def relocate_file(path: Path, *, dry_run: bool = False) -> str:
    text = path.read_bytes().decode("utf-8")
    status, updated = relocate_text(text)
    if status != "moved" or dry_run:
        return status
    ensure_backup(path)
    mode = path.stat().st_mode & 0o777
    _atomic_write_bytes(path, updated.encode("utf-8"), mode)
    return status


def iter_course_dirs(data_root: Path, workspace: str | None) -> Iterable[Path]:
    if workspace:
        home = exporter.space_home(data_root, workspace)
        yield exporter.course_dir_from_home(home)
        return
    for home in exporter.iter_space_homes(data_root):
        yield exporter.course_dir_from_home(home)


def _course_slug(course_dir: Path) -> str:
    map_path = course_dir / exporter.COURSE_MAP_FILENAME
    try:
        document = json.loads(map_path.read_text(encoding="utf-8"))
        slug = str(document.get("slug") or "")
    except (OSError, UnicodeDecodeError, ValueError, AttributeError):
        slug = ""
    return slug or course_dir.name


def relocate_course(course_dir: Path, *, dry_run: bool = False) -> dict[str, int]:
    lectures_dir = course_dir / exporter.MD_DIRNAME / "lectures"
    moved = 0
    skipped = 0
    if lectures_dir.is_dir():
        for path in sorted(lectures_dir.glob("*.md")):
            if not exporter.LECTURE_FILE.match(path.name) or not path.is_file():
                continue
            status = relocate_file(path, dry_run=dry_run)
            if status == "moved":
                moved += 1
            else:
                skipped += 1
    return {"moved": moved, "skipped": skipped}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Move lecture Markdown check sections before the overview.",
    )
    parser.add_argument(
        "--data-root",
        default=None,
        help="deployment data root holding user/workspaces (default: $DEEPTUTOR_DATA_ROOT or ./data)",
    )
    parser.add_argument("--workspace", default=None, help="migrate only this Space id")
    parser.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_root = (
        Path(args.data_root).expanduser() if args.data_root else exporter.default_data_root()
    )
    if not data_root.is_dir():
        print(f"error: data root not found: {data_root}", file=sys.stderr)
        return 2
    try:
        course_dirs = list(iter_course_dirs(data_root, args.workspace))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not course_dirs:
        print("error: no Space under this data root has a course map", file=sys.stderr)
        return 1

    failures = 0
    for course_dir in course_dirs:
        if not (course_dir / exporter.COURSE_MAP_FILENAME).is_file():
            print(
                f"skip {course_dir}: no {exporter.COURSE_MAP_FILENAME}",
                file=sys.stderr,
            )
            failures += 1
            continue
        report = relocate_course(course_dir, dry_run=args.dry_run)
        prefix = "[dry-run] " if args.dry_run else ""
        print(
            f"{prefix}{_course_slug(course_dir)}: moved {report['moved']} files, "
            f"skipped {report['skipped']} files → {course_dir / exporter.MD_DIRNAME}"
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
