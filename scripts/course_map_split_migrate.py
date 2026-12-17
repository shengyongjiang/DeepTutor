#!/usr/bin/env python3
"""Move a course map's prose out of ``course_map.json`` into ``courses/md/``.

The document keeps only wiring (ids, PDF paths and page counts, outlines and
concept graph edges); titles, reading lists and concept definitions become
Markdown, which is the hand-edited source of truth. Existing Markdown files are
preserved, missing ones are rendered from the legacy document first, and the
original JSON is kept as ``course_map.json.pre-split.bak``. Running it again on
an already-split course changes nothing.

    python3 scripts/course_map_split_migrate.py --data-root data --dry-run
    python3 scripts/course_map_split_migrate.py --data-root data
    python3 scripts/course_map_split_migrate.py --data-root data --workspace ws_demo
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any, Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
for entry in (str(SCRIPT_DIR), str(REPO_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import course_md_export as exporter  # noqa: E402
from deeptutor.services.course_map.content import (  # noqa: E402
    CONTENT_SCHEMA_VERSION,
    is_split_document,
    split_course_document,
)

BACKUP_FILENAME = "course_map.json.pre-split.bak"


def _replace_temp(temp_name: str, target: Path, mode: int) -> None:
    os.chmod(temp_name, mode)
    os.replace(temp_name, target)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = text if text.endswith("\n") else f"{text}\n"
    mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
    handle, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_temp(temp_name, path, mode)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def atomic_copy(source: Path, target: Path) -> None:
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    data = source.read_bytes()
    mode = source.stat().st_mode & 0o777
    handle, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_temp(temp_name, target, mode)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def _json_bytes(document: dict[str, Any]) -> bytes:
    return (
        json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def _missing_markdown(course: exporter.Course) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = [("index.md", exporter.render_index(course))]
    if course.concepts:
        entries.append(("concepts.md", exporter.render_concepts(course)))
    for lecture in course.lectures:
        number = int(lecture.get("n") or 0)
        if number:
            entries.append(
                (
                    f"lectures/{number:02d}.md",
                    exporter.render_lecture(course, lecture),
                )
            )
    return entries


def migrate_course(course_dir: Path, *, dry_run: bool = False) -> dict[str, Any]:
    map_path = course_dir / exporter.COURSE_MAP_FILENAME
    original_bytes = map_path.read_bytes()
    original_size = len(original_bytes)
    document = json.loads(original_bytes.decode("utf-8"))
    report: dict[str, Any] = {
        "course_dir": str(course_dir),
        "before": original_size,
        "after": original_size,
        "changed": False,
        "already_split": False,
        "moved": [],
        "created": [],
        "skipped": [],
    }
    if is_split_document(document):
        report["already_split"] = True
        report["skipped"].append(exporter.COURSE_MAP_FILENAME + " (already split)")
        return report

    slug = str(document.get("slug") or course_dir.name)
    report["slug"] = slug
    legacy_course = exporter.Course(copy.deepcopy(document))
    md_dir = course_dir / exporter.MD_DIRNAME
    backup_path = course_dir / BACKUP_FILENAME
    if not dry_run:
        if backup_path.exists():
            report["skipped"].append(BACKUP_FILENAME + " (existing backup kept)")
        else:
            atomic_copy(map_path, backup_path)

    for relative, text in _missing_markdown(legacy_course):
        target = md_dir / relative
        if target.exists():
            report["skipped"].append(f"md/{relative} (existing)")
            continue
        report["created"].append(f"md/{relative}")
        if not dry_run:
            atomic_write_text(target, text)

    slim, moved = split_course_document(document)
    slim["schema_version"] = CONTENT_SCHEMA_VERSION
    new_bytes = _json_bytes(slim)
    report["moved"] = moved
    report["after"] = len(new_bytes)

    if new_bytes == original_bytes and not report["created"]:
        return report

    report["changed"] = True
    if dry_run:
        return report

    atomic_write_text(map_path, new_bytes.decode("utf-8"))
    return report


def iter_course_dirs(data_root: Path, workspace: str | None) -> Iterable[Path]:
    if workspace:
        home = exporter.space_home(data_root, workspace)
        yield exporter.course_dir_from_home(home)
        return
    for home in exporter.iter_space_homes(data_root):
        yield exporter.course_dir_from_home(home)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Split course_map.json into wiring (JSON) and content (md/).",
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
    data_root = Path(args.data_root).expanduser() if args.data_root else exporter.default_data_root()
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
        map_path = course_dir / exporter.COURSE_MAP_FILENAME
        if not map_path.is_file():
            print(f"skip {course_dir}: no {exporter.COURSE_MAP_FILENAME}", file=sys.stderr)
            failures += 1
            continue
        report = migrate_course(course_dir, dry_run=args.dry_run)
        slug = report.get("slug") or course_dir.parent.name
        if report["already_split"]:
            print(
                f"{slug}: already split ({report['before']} bytes; skipped) → {course_dir}"
            )
            continue
        prefix = "[dry-run] " if args.dry_run else ""
        before = report["before"]
        after = report["after"]
        drop = (before - after) * 100 / before if before else 0
        print(
            f"{prefix}{slug}: {before} → {after} bytes (-{drop:.1f}%) → {course_dir}"
        )
        print("  moved: " + (", ".join(report["moved"]) if report["moved"] else "(none)"))
        print(
            "  created: "
            + (", ".join(report["created"]) if report["created"] else "(none)")
        )
        print(
            "  skipped: "
            + (", ".join(report["skipped"]) if report["skipped"] else "(none)")
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
