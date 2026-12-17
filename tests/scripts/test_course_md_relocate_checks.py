"""One-shot move of lecture checklists from the end of the page to the top."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import time

from deeptutor.services.course_map.content import parse_lecture_markdown


def _load():
    module_path = Path(__file__).resolve().parents[2] / "scripts" / "course_md_relocate_checks.py"
    module_name = "course_md_relocate_checks_under_test"
    sys.modules.pop(module_name, None)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


relocate = _load()

OLD_LECTURE = (
    "---\n"
    'title: "L01 · 课程概览"\n'
    "---\n"
    "\n"
    "# L01 · 课程概览\n"
    "\n"
    "[← 课程大纲](../index.md) · [下一讲 L02](02.md)\n"
    "\n"
    "## 本讲概览\n"
    "\n"
    "| 项目 | 内容 |\n"
    "|---|---|\n"
    "| 学习检查 | 2 项 |\n"
    "\n"
    "## 阅读\n"
    "\n"
    "本讲没有指定阅读。\n"
    "\n"
    "## 学习检查\n"
    "\n"
    "- [x] 看完视频\n"
    "- [ ] 整理笔记\n"
)

MOVED_LECTURE = (
    "---\n"
    'title: "L01 · 课程概览"\n'
    "---\n"
    "\n"
    "# L01 · 课程概览\n"
    "\n"
    "[← 课程大纲](../index.md) · [下一讲 L02](02.md)\n"
    "\n"
    "## 学习检查\n"
    "\n"
    "- [x] 看完视频\n"
    "- [ ] 整理笔记\n"
    "\n"
    "## 本讲概览\n"
    "\n"
    "| 项目 | 内容 |\n"
    "|---|---|\n"
    "| 学习检查 | 2 项 |\n"
    "\n"
    "## 阅读\n"
    "\n"
    "本讲没有指定阅读。\n"
)

NO_CHECKS = (
    "---\n"
    'title: "L02 · 工具"\n'
    "---\n"
    "\n"
    "# L02 · 工具\n"
    "\n"
    "[← 课程大纲](../index.md) · [上一讲 L01](01.md)\n"
    "\n"
    "## 本讲概览\n"
    "\n"
    "| 项目 | 内容 |\n"
    "|---|---|\n"
)


def make_space(data_root: Path, workspace: str, slug: str) -> Path:
    courses = (
        data_root
        / "user"
        / "workspaces"
        / workspace
        / ".deeptutor"
        / "data"
        / "user"
        / "workspace"
        / "courses"
    )
    lectures = courses / "md" / "lectures"
    lectures.mkdir(parents=True)
    (courses / "course_map.json").write_text(
        json.dumps({"schema_version": 2, "slug": slug}, ensure_ascii=False),
        encoding="utf-8",
    )
    return courses


def test_moves_checks_and_leaves_every_other_byte_alone(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo", "demo-course")
    lectures = courses / "md" / "lectures"
    old = lectures / "01.md"
    old.write_text(OLD_LECTURE, encoding="utf-8")
    absent = lectures / "02.md"
    absent.write_text(NO_CHECKS, encoding="utf-8")
    already = lectures / "03.md"
    already.write_text(MOVED_LECTURE, encoding="utf-8")

    exit_code = relocate.main(["--data-root", str(data_root)])

    assert exit_code == 0
    assert old.read_text(encoding="utf-8") == MOVED_LECTURE
    assert old.with_name("01.md.pre-relocate.bak").read_text(
        encoding="utf-8"
    ) == OLD_LECTURE
    assert absent.read_text(encoding="utf-8") == NO_CHECKS
    assert not absent.with_name("02.md.pre-relocate.bak").exists()
    assert already.read_text(encoding="utf-8") == MOVED_LECTURE
    assert not already.with_name("03.md.pre-relocate.bak").exists()
    # Atomic writes leave no temp file beside the lecture.
    assert not [path for path in lectures.iterdir() if path.name.startswith(".")]
    out = capsys.readouterr().out
    assert "demo-course: moved 1 files, skipped 2 files" in out


def test_running_again_changes_nothing(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo", "demo-course")
    lecture = courses / "md" / "lectures" / "01.md"
    lecture.write_text(OLD_LECTURE, encoding="utf-8")
    assert relocate.main(["--data-root", str(data_root)]) == 0
    first = lecture.read_bytes()
    backup = lecture.with_name("01.md.pre-relocate.bak")
    backup_bytes = backup.read_bytes()
    mtime = lecture.stat().st_mtime_ns
    time.sleep(0.01)

    assert relocate.main(["--data-root", str(data_root)]) == 0

    assert lecture.read_bytes() == first
    assert lecture.stat().st_mtime_ns == mtime
    assert backup.read_bytes() == backup_bytes
    out = capsys.readouterr().out
    assert "moved 0 files, skipped 1 files" in out


def test_existing_backup_is_not_overwritten(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo", "demo-course")
    lecture = courses / "md" / "lectures" / "01.md"
    lecture.write_text(OLD_LECTURE, encoding="utf-8")
    backup = lecture.with_name("01.md.pre-relocate.bak")
    backup.write_text("older backup\n", encoding="utf-8")

    assert relocate.main(["--data-root", str(data_root)]) == 0

    assert backup.read_text(encoding="utf-8") == "older backup\n"
    assert lecture.read_text(encoding="utf-8") == MOVED_LECTURE


def test_dry_run_writes_nothing(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo", "demo-course")
    lecture = courses / "md" / "lectures" / "01.md"
    lecture.write_text(OLD_LECTURE, encoding="utf-8")

    exit_code = relocate.main(["--data-root", str(data_root), "--dry-run"])

    assert exit_code == 0
    assert lecture.read_text(encoding="utf-8") == OLD_LECTURE
    assert not lecture.with_name("01.md.pre-relocate.bak").exists()
    out = capsys.readouterr().out
    assert "[dry-run]" in out
    assert "moved 1 files, skipped 0 files" in out


def test_workspace_option_migrates_only_that_space(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    one = make_space(data_root, "ws_one", "course-one")
    two = make_space(data_root, "ws_two", "course-two")
    lecture_one = one / "md" / "lectures" / "01.md"
    lecture_two = two / "md" / "lectures" / "01.md"
    lecture_one.write_text(OLD_LECTURE, encoding="utf-8")
    lecture_two.write_text(OLD_LECTURE, encoding="utf-8")

    assert relocate.main(["--data-root", str(data_root), "--workspace", "ws_one"]) == 0

    assert lecture_one.read_text(encoding="utf-8") == MOVED_LECTURE
    assert lecture_two.read_text(encoding="utf-8") == OLD_LECTURE
    assert not lecture_two.with_name("01.md.pre-relocate.bak").exists()


def test_moved_checks_still_parse() -> None:
    parsed = parse_lecture_markdown(MOVED_LECTURE, 1)

    assert [(check.label, check.done) for check in parsed.checks] == [
        ("看完视频", True),
        ("整理笔记", False),
    ]
