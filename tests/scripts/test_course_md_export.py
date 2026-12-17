"""The Markdown export: what it renders, and what it is allowed to touch.

The export is the only writer of ``courses/md/``, and both the app and any
external Markdown tool read the result. Three properties matter here:

* the outline keeps modules and their lectures together, with counters that
  match the course document rather than a second copy of the arithmetic;
* the files are self-contained — relative links only, so the directory opens
  from any editor — and a re-run writes nothing when nothing changed;
* a lecture that disappeared from the map cannot leave a stale page behind,
  and nothing outside the Markdown directory is ever deleted.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

import pytest


def _load():
    module_path = Path(__file__).resolve().parents[2] / "scripts" / "course_md_export.py"
    module_name = "course_md_export_under_test"
    sys.modules.pop(module_name, None)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


exporter = _load()

COURSE = {
    "schema_version": 1,
    "slug": "demo-course",
    "name": "DEMO 101",
    "title": "Agents",
    "semester": "Fall 2026",
    "course_url": "https://example.test/demo",
    "updated_at": "2026-09-01T00:00:00+00:00",
    "modules": [
        {"id": "m1", "name": "导论", "name_en": "Intro", "lectures": [1, 2]},
        {"id": "m2", "name": "进阶", "name_en": "Advanced", "lectures": [3]},
    ],
    "clusters": {"base": {"zh": "基础", "en": "Foundations", "order": 0}},
    "concepts": [
        {
            "id": "agent-loop",
            "name": "Agent Loop",
            "zh": "智能体循环",
            "en": "Agent Loop",
            "cluster": "base",
            "cluster_zh": "基础",
            "lecture": 1,
            "page": 3,
            "pages": [3, 4],
            "definition": "模型与环境往返直到任务完成。",
            "why": "它是一切工具调用的骨架。",
            "pre": [],
            "vs": ["tool-use"],
        },
        {
            "id": "tool-use",
            "name": "Tool Use",
            "zh": "工具调用",
            "en": "Tool Use",
            "cluster": "base",
            "cluster_zh": "基础",
            "lecture": 2,
            "page": 7,
            "pages": [7],
            "definition": "把外部能力挂在模型上。",
            "why": "循环需要动作。",
            "pre": ["agent-loop"],
            "vs": ["agent-loop"],
        },
    ],
    "lectures": [
        {
            "n": 1,
            "title": "Course Overview",
            "zh": "课程概览",
            "module": "Intro",
            "date": "2026-09-01",
            "videos": {
                "youtube": "https://www.youtube.com/watch?v=demo1",
                "youtube_title": "Demo Lecture 1",
                "youtube_edition": "Fall 2026",
                "zh": {
                    "url": "https://b23.tv/demo1",
                    "label": "中文配音",
                    "title": "第一讲",
                },
                "en": None,
            },
            "slides": {
                "label": "Lecture 01 slides",
                "pages": 39,
                "path": "/app/data/slides/L01.pdf",
                "url": "https://example.test/slides/01.pdf",
                "outline": [
                    {"p": 1, "title": "What Are Agents?", "section": "Opening"},
                    {"p": 2, "title": "The Loop", "section": "Opening"},
                    {"p": 3, "title": "Acting", "section": "Tools"},
                ],
            },
            "readings": [
                {
                    "id": "paper-1",
                    "label": "ReAct",
                    "type": "pdf",
                    "required": True,
                    "pages": 12,
                    "url": "https://example.test/react.pdf",
                    "path": "",
                }
            ],
            "concepts": [],
            "checks": [{"id": "c1", "label": "跑通最小 demo", "done": False}],
            "quiz_count": 3,
        },
        {
            "n": 2,
            "title": "Tools",
            "zh": "工具",
            "module": "Intro",
            "date": "2026-09-03",
            "videos": {},
            "slides": {"label": "Lecture 02 slides", "pages": 20, "url": "", "outline": []},
            "readings": [],
            "concepts": [],
            "checks": [],
        },
        {
            "n": 3,
            "title": "Planning",
            "zh": "规划",
            "module": "Advanced",
            "date": "2026-09-08",
            "videos": {},
            "slides": {"label": "Lecture 03 slides", "pages": 10, "url": "", "outline": []},
            "readings": [],
            "concepts": [],
            "checks": [],
        },
    ],
}


def course(home: Path, document: dict | None = None) -> "exporter.Course":
    directory = exporter.course_dir_from_home(home)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "course_map.json").write_text(
        json.dumps(document or COURSE, ensure_ascii=False), encoding="utf-8"
    )
    return exporter.load_course(directory)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #


def test_index_keeps_modules_with_their_lectures_and_counters(tmp_path: Path) -> None:
    home = tmp_path / "space"
    rendered = exporter.render_index(course(home))

    assert rendered.startswith("---\n")
    assert 'title: "DEMO 101"' in rendered
    assert "lectures: 3" in rendered
    assert "slide_pages: 69" in rendered
    assert "readings: 1" in rendered
    assert "concepts: 2" in rendered
    # Each module owns its rows, in the declared order, and the lecture link is
    # the file the export actually wrote.
    assert rendered.index("### 1 · 导论") < rendered.index("### 2 · 进阶")
    intro = rendered[rendered.index("### 1 · 导论") : rendered.index("### 2 · 进阶")]
    assert "[课程概览](lectures/01.md)" in intro
    assert "[工具](lectures/02.md)" in intro
    assert "[规划](lectures/03.md)" not in intro
    # Counters come from the lecture rows, not from a second hand-kept tally.
    assert "| 1 | 导论 | L01–L02 | 59 | 1 | 2 |" in rendered
    assert "| 2 | 进阶 | L03 | 10 | 0 | 0 |" in rendered


def test_a_lecture_outside_every_module_is_still_reachable(tmp_path: Path) -> None:
    document = json.loads(json.dumps(COURSE))
    document["modules"] = [{"id": "m1", "name": "导论", "lectures": [1]}]
    rendered = exporter.render_index(course(tmp_path / "space", document))

    assert "### 其他讲次" in rendered
    assert "[工具](lectures/02.md)" in rendered


def test_lecture_page_carries_video_deck_readings_and_concepts(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    rendered = exporter.render_lecture(exported, exported.by_number[1])

    assert "lecture: 1" in rendered
    assert "slides_pages: 39" in rendered
    assert "# L01 · 课程概览" in rendered
    assert "> Course Overview" in rendered
    # Navigation stays inside the export: relative, and no lecture 00.
    assert "[← 课程大纲](../index.md)" in rendered
    assert "[上一讲" not in rendered
    assert "[下一讲 L02](02.md)" in rendered
    # The deck section is the deck's name, page count and links, nothing per
    # page: a thousand-slide lecture is only ever three lines.
    deck = rendered[rendered.index("## 幻灯片") : rendered.index("## 阅读")]
    assert "**Lecture 01 slides** · 39 页" in deck
    assert "- [在线打开 / 下载 PDF](https://example.test/slides/01.pdf)" in deck
    assert "- 本地文件：`L01.pdf`" in deck
    assert "### 幻灯片大纲" not in rendered
    assert "#page=1" not in deck
    assert "| ✓ | ReAct | pdf | 12 | <https://example.test/react.pdf> |" in rendered
    assert "幻灯片：[p.3](https://example.test/slides/01.pdf#page=3)、" in rendered
    assert "**关系**：易混 工具调用" in rendered
    assert "- [ ] 跑通最小 demo" in rendered
    assert "- **中文配音**：[第一讲](https://b23.tv/demo1)" in rendered


def test_lecture_checks_sit_after_nav_and_before_overview(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    rendered = exporter.render_lecture(exported, exported.by_number[1])

    nav = rendered.index("[← 课程大纲](../index.md)")
    checks = rendered.index("## 学习检查")
    overview = rendered.index("## 本讲概览")
    assert nav < checks < overview
    block = rendered[checks:overview]
    assert block == "## 学习检查\n\n- [ ] 跑通最小 demo\n\n"
    # The overview table keeps its own summary row.
    assert "| 学习检查 | 1 项 |" in rendered[overview:]
    # A lecture without checks gets no empty section.
    plain = exporter.render_lecture(exported, exported.by_number[3])
    assert "## 学习检查" not in plain


def test_concept_table_groups_by_cluster(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    rendered = exporter.render_concepts(exported)

    assert "## 基础 · Foundations" in rendered
    assert "| 智能体循环 | Agent Loop | [L01](lectures/01.md) | 3、4 |" in rendered
    assert "| 工具调用 | Tool Use | [L02](lectures/02.md) | 7 |" in rendered


def test_a_lecture_without_a_deck_or_readings_says_so(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    rendered = exporter.render_lecture(exported, exported.by_number[3])

    assert "本讲没有指定阅读。" in rendered
    assert "本讲没有登记概念。" in rendered
    # A deck with no public URL stays text: there is nothing to link to.
    assert "| 幻灯片 | Lecture 03 slides · 10 页 |" in rendered


def test_a_lecture_without_a_deck_page_count_does_not_claim_zero(tmp_path: Path) -> None:
    home = tmp_path / "space"
    document = json.loads(json.dumps(COURSE))
    document["lectures"][2]["slides"]["pages"] = 0
    exported = course(home, document)
    rendered = exporter.render_lecture(exported, exported.by_number[3])

    assert "| 幻灯片 | Lecture 03 slides |" in rendered
    assert "0 页" not in rendered


# --------------------------------------------------------------------------- #
# writing
# --------------------------------------------------------------------------- #


def test_a_second_run_writes_nothing(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    destination = exporter.course_dir_from_home(home) / "md"

    first = exporter.render_course(exported, destination)
    second = exporter.render_course(exported, destination)

    assert first == {"files": 5, "changed": 5, "removed": 0, "retained": 0}
    assert second == {"files": 5, "changed": 0, "removed": 0, "retained": 5}
    assert (destination / "index.md").is_file()
    assert (destination / "concepts.md").is_file()
    assert len(list((destination / "lectures").glob("*.md"))) == 3
    mtimes = {
        path.relative_to(destination): path.stat().st_mtime_ns
        for path in destination.rglob("*.md")
    }
    third = exporter.render_course(exported, destination)
    assert third["changed"] == 0
    for relative, mtime in mtimes.items():
        assert (destination / relative).stat().st_mtime_ns == mtime


def test_a_removed_lecture_does_not_leave_a_stale_page(tmp_path: Path) -> None:
    home = tmp_path / "space"
    exported = course(home)
    destination = exporter.course_dir_from_home(home) / "md"
    exporter.render_course(exported, destination)
    # A file the generator does not own must survive the next run.
    keep = destination / "notes.md"
    keep.write_text("mine\n", encoding="utf-8")

    document = json.loads(json.dumps(COURSE))
    document["lectures"] = document["lectures"][:2]
    document["modules"][1]["lectures"] = []
    report = exporter.render_course(exporter.Course(document), destination)

    assert report["removed"] == 1
    assert not (destination / "lectures" / "03.md").exists()
    assert keep.read_text(encoding="utf-8") == "mine\n"


def test_space_home_rejects_anything_but_a_space_id(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        exporter.space_home(tmp_path, "../etc")
    assert exporter.space_home(tmp_path, "ws_demo").name == ".deeptutor"


def test_main_exports_one_space_under_a_data_root(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    course(home)

    exit_code = exporter.main(["--data-root", str(data_root), "--space", "ws_demo"])

    assert exit_code == 0
    md = exporter.course_dir_from_home(home) / "md"
    assert (md / "lectures" / "01.md").is_file()
    assert "demo-course: 5 files" in capsys.readouterr().out


def test_main_with_all_keeps_one_directory_per_course(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    course(home)
    out = tmp_path / "site"

    assert exporter.main(["--data-root", str(data_root), "--all", "--out", str(out)]) == 0

    # `--all` writes <out>/<slug>/ even when only one Space matches, so adding
    # a second course never reshuffles the first one's paths.
    assert (out / "demo-course" / "index.md").is_file()
    assert (out / "demo-course" / "lectures" / "01.md").is_file()


def test_main_without_a_course_map_fails_loudly(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    (data_root / "user" / "workspaces").mkdir(parents=True)

    assert exporter.main(["--data-root", str(data_root), "--all"]) == 1
    assert "no Space under this data root has a course map" in capsys.readouterr().err


def test_locked_files_are_skipped_and_reported(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    exported = course(home)
    md = exporter.course_dir_from_home(home) / "md"
    exporter.render_course(exported, md)
    # A hand edit the learner protected from regeneration.
    edited = "# My outline\n"
    (md / "index.md").write_text(edited, encoding="utf-8")
    (md / ".locks.json").write_text(
        json.dumps(
            {
                "index.md": {
                    "locked": True,
                    "locked_at": "2026-12-17T00:00:00+00:00",
                    "locked_by": "user",
                }
            }
        ),
        encoding="utf-8",
    )

    report = exporter.render_course(exported, md)

    assert (md / "index.md").read_text(encoding="utf-8") == edited
    assert report["skipped"] == ["index.md"]
    assert report["changed"] == 0

    # A content change that would normally rewrite the other files still does,
    # while the locked outline stays untouched and the run lists what it skipped.
    document = json.loads(json.dumps(COURSE))
    document["title"] = "Changed title"
    exit_code = exporter.main(["--data-root", str(data_root), "--space", "ws_demo"])
    assert exit_code == 0
    assert (md / "index.md").read_text(encoding="utf-8") == edited
    out = capsys.readouterr().out
    assert "跳过 1 个已锁定文件" in out
    assert "index.md" in out


def test_existing_markdown_is_never_overwritten_and_reports_retained(
    tmp_path: Path, capsys
) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    exported = course(home)
    md = exporter.course_dir_from_home(home) / "md"
    exporter.render_course(exported, md)
    hand_edited = "# 我手改的大纲\n\n保留这一段。\n"
    (md / "index.md").write_text(hand_edited, encoding="utf-8")
    lecture_edit = (md / "lectures" / "02.md").read_text(encoding="utf-8") + "\n手改补充\n"
    (md / "lectures" / "02.md").write_text(lecture_edit, encoding="utf-8")

    exit_code = exporter.main(["--data-root", str(data_root), "--space", "ws_demo"])

    assert exit_code == 0
    assert (md / "index.md").read_text(encoding="utf-8") == hand_edited
    assert (md / "lectures" / "02.md").read_text(encoding="utf-8") == lecture_edit
    out = capsys.readouterr().out
    assert "保留 5 个已有正文文件" in out


def test_a_missing_lecture_is_regenerated_from_the_wiring(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    exported = course(home)
    md = exporter.course_dir_from_home(home) / "md"
    exporter.render_course(exported, md)
    (md / "lectures" / "02.md").unlink()

    report = exporter.render_course(exported, md)

    assert report["retained"] == 4
    assert report["changed"] == 1
    regenerated = (md / "lectures" / "02.md").read_text(encoding="utf-8")
    assert "L02 · 工具" in regenerated
    assert "Demo Lecture 2" not in regenerated  # no invented content


def test_missing_lecture_regenerates_after_split_and_keeps_hand_edits(
    tmp_path: Path, capsys
) -> None:
    data_root = tmp_path / "data"
    home = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor"
    exported = course(home)
    md = exporter.course_dir_from_home(home) / "md"
    exporter.render_course(exported, md)
    # Split the map on disk, then hand-edit one lecture and delete another.
    from deeptutor.services.course_map.content import split_course_document

    directory = exporter.course_dir_from_home(home)
    document = json.loads((directory / "course_map.json").read_text(encoding="utf-8"))
    slim, _moved = split_course_document(document)
    (directory / "course_map.json").write_text(
        json.dumps(slim, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    edited = (md / "lectures" / "01.md").read_text(encoding="utf-8") + "\n自定义\n"
    (md / "lectures" / "01.md").write_text(edited, encoding="utf-8")
    (md / "lectures" / "03.md").unlink()

    exit_code = exporter.main(["--data-root", str(data_root), "--space", "ws_demo"])

    assert exit_code == 0
    assert (md / "lectures" / "01.md").read_text(encoding="utf-8") == edited
    regenerated = (md / "lectures" / "03.md").read_text(encoding="utf-8")
    assert "L03" in regenerated
    out = capsys.readouterr().out
    assert "保留 4 个已有正文文件" in out
