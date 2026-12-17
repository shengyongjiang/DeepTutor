"""The one-shot split of course_map.json into wiring + Markdown prose."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import time


def _load(name: str, filename: str):
    module_path = Path(__file__).resolve().parents[2] / "scripts" / filename
    module_name = f"{name}_under_test"
    sys.modules.pop(module_name, None)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


migrate = _load("course_map_split_migrate", "course_map_split_migrate.py")


def legacy_document(slug: str = "demo-course") -> dict:
    return {
        "schema_version": 1,
        "slug": slug,
        "name": "DEMO 101",
        "title": "Agents",
        "semester": "Fall 2026",
        "updated_at": "2026-09-01T00:00:00+00:00",
        "course_url": "https://example.test/demo",
        "source_roots": ["/app/data/courses"],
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
                "definition": "观察→行动。",
                "why": "后续每一讲都在补它。",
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
                "definition": "调用外部能力。",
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
                "videos": {"youtube": "https://www.youtube.com/watch?v=demo1"},
                "slides": {
                    "label": "Lecture 01 slides",
                    "pages": 39,
                    "path": "/app/data/courses/L01.pdf",
                    "url": "https://example.test/slides/01.pdf",
                    "reading_workspace_id": "rw_demo",
                    "reading_material_id": "material_demo",
                    "outline": [{"p": 1, "title": "What Are Agents?", "section": "Intro"}],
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
                        "reading_workspace_id": "rw_demo",
                        "reading_material_id": "material_1",
                        "note": "必读论文",
                    }
                ],
                "concepts": [
                    {
                        "id": "agent-loop",
                        "name": "Agent Loop",
                        "zh": "智能体循环",
                        "definition": "观察→行动。",
                        "page": 3,
                        "pre": [],
                        "vs": ["tool-use"],
                    }
                ],
                "checks": [{"id": "video", "label": "看完视频", "done": False}],
                "mastery_topic_id": "topic_demo_1",
                "practice_category_id": 7,
                "quiz_count": 6,
                "notebook_id": "nb_demo",
            },
            {
                "n": 2,
                "title": "Tool Use",
                "zh": "工具使用",
                "module": "Intro",
                "date": "2026-09-08",
                "slides": {"pages": 0},
                "readings": [],
                "concepts": [],
                "checks": [],
            },
            {
                "n": 3,
                "title": "Planning",
                "zh": "规划",
                "module": "Advanced",
                "date": "2026-09-15",
                "slides": {"pages": 20, "path": ""},
                "readings": [],
                "concepts": [],
                "checks": [],
            },
        ],
    }


def make_space(data_root: Path, workspace: str, document: dict | None = None) -> Path:
    home = data_root / "user" / "workspaces" / workspace / ".deeptutor"
    courses = home / "data" / "user" / "workspace" / "courses"
    courses.mkdir(parents=True)
    (courses / "course_map.json").write_text(
        json.dumps(document or legacy_document(), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return courses


def test_migration_splits_wiring_content_and_backs_up(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    original = (courses / "course_map.json").read_bytes()

    exit_code = migrate.main(["--data-root", str(data_root)])

    assert exit_code == 0
    backup = courses / "course_map.json.pre-split.bak"
    assert backup.exists()
    assert backup.read_bytes() == original
    slim = json.loads((courses / "course_map.json").read_text(encoding="utf-8"))
    assert slim["schema_version"] == 2
    assert len((courses / "course_map.json").read_bytes()) < len(original)
    assert "name" not in slim and "title" not in slim
    assert "definition" not in slim["concepts"][0]
    assert "zh" not in slim["lectures"][0]
    # Wiring survives intact.
    lecture = slim["lectures"][0]
    assert lecture["mastery_topic_id"] == "topic_demo_1"
    assert lecture["practice_category_id"] == 7
    assert lecture["notebook_id"] == "nb_demo"
    assert lecture["slides"]["reading_material_id"] == "material_demo"
    assert lecture["slides"]["outline"] == [
        {"p": 1, "title": "What Are Agents?", "section": "Intro"}
    ]
    assert lecture["readings"][0]["reading_material_id"] == "material_1"
    assert slim["concepts"][1]["pre"] == ["agent-loop"]
    assert slim["concepts"][0]["vs"] == ["tool-use"]
    # Markdown files were generated because the course had none.
    for relative in (
        "index.md",
        "concepts.md",
        "lectures/01.md",
        "lectures/02.md",
        "lectures/03.md",
    ):
        assert (courses / "md" / relative).is_file(), relative
    out = capsys.readouterr().out
    assert "→" in out and "moved:" in out and "skipped:" in out
    assert "lectures/01.md" in out


def test_migration_is_idempotent(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    assert migrate.main(["--data-root", str(data_root)]) == 0
    first_json = (courses / "course_map.json").read_bytes()
    first_backup = (courses / "course_map.json.pre-split.bak").read_bytes()
    md_files = sorted((courses / "md").rglob("*.md"))
    mtimes = {path: path.stat().st_mtime_ns for path in md_files}
    time.sleep(0.01)

    assert migrate.main(["--data-root", str(data_root)]) == 0

    assert (courses / "course_map.json").read_bytes() == first_json
    assert (courses / "course_map.json.pre-split.bak").read_bytes() == first_backup
    for path, mtime in mtimes.items():
        assert path.stat().st_mtime_ns == mtime
    assert "already split" in capsys.readouterr().out


def test_dry_run_writes_nothing(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    original = (courses / "course_map.json").read_bytes()

    exit_code = migrate.main(["--data-root", str(data_root), "--dry-run"])

    assert exit_code == 0
    assert (courses / "course_map.json").read_bytes() == original
    assert not (courses / "course_map.json.pre-split.bak").exists()
    assert not (courses / "md").exists()
    out = capsys.readouterr().out
    assert "[dry-run]" in out
    assert "moved:" in out
    # The report still predicts the smaller size.
    assert "→" in out


def test_single_workspace_migrates_only_that_space(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    one = make_space(data_root, "ws_one", legacy_document("course-one"))
    two = make_space(data_root, "ws_two", legacy_document("course-two"))
    original_two = (two / "course_map.json").read_bytes()

    assert migrate.main(["--data-root", str(data_root), "--workspace", "ws_one"]) == 0

    assert json.loads((one / "course_map.json").read_text(encoding="utf-8"))["schema_version"] == 2
    assert (two / "course_map.json").read_bytes() == original_two
    assert not (two / "course_map.json.pre-split.bak").exists()
    assert not (two / "md").exists()


def test_existing_markdown_is_preserved_and_missing_pages_generated(
    tmp_path: Path, capsys
) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    md = courses / "md"
    (md / "lectures").mkdir(parents=True)
    edited = "# 手写的 L01\n\n不要覆盖我。\n"
    (md / "lectures" / "01.md").write_text(edited, encoding="utf-8")

    assert migrate.main(["--data-root", str(data_root)]) == 0

    assert (md / "lectures" / "01.md").read_text(encoding="utf-8") == edited
    assert (md / "lectures" / "02.md").is_file()
    assert (md / "index.md").is_file()
    out = capsys.readouterr().out
    assert "md/lectures/01.md (existing)" in out


def test_an_existing_backup_is_not_overwritten(tmp_path: Path, capsys) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    backup = courses / "course_map.json.pre-split.bak"
    backup.write_text("older backup", encoding="utf-8")

    assert migrate.main(["--data-root", str(data_root)]) == 0

    assert backup.read_text(encoding="utf-8") == "older backup"
    assert "course_map.json.pre-split.bak (existing backup kept)" in capsys.readouterr().out


def test_migrated_map_reads_back_through_the_store(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    courses = make_space(data_root, "ws_demo")
    assert migrate.main(["--data-root", str(data_root)]) == 0

    from deeptutor.services.course_map.store import CourseMapStore
    from deeptutor.services.course_map.view import concept_graph, lecture_payload, overview
    from deeptutor.services.course_map.models import CourseProgress

    course = CourseMapStore(courses).course_map()
    assert course is not None
    progress = CourseProgress()
    body = overview(course, progress)
    assert body["course"]["name"] == "DEMO 101"
    assert body["lectures"][0]["mastery_topic_id"] == "topic_demo_1"
    assert body["lectures"][0]["practice_category_id"] == 7
    assert body["lectures"][0]["notebook_id"] == "nb_demo"
    assert body["lectures"][0]["zh"] == "课程概览"
    graph = concept_graph(course, progress)
    concept = next(row for row in graph["concepts"] if row["id"] == "agent-loop")
    assert concept["definition"] == "观察→行动。"
    assert concept["vs"] == ["tool-use"]
    lecture = lecture_payload(course, progress, course.lectures[0])["lecture"]
    assert lecture["slides"]["outline"][0]["title"] == "What Are Agents?"
    assert lecture["slides"]["reading_material_id"] == "material_demo"
    assert lecture["readings"][0]["label"] == "ReAct"
    assert lecture["readings"][0]["reading_material_id"] == "material_1"
    assert lecture["concepts"][0]["definition"] == "观察→行动。"
