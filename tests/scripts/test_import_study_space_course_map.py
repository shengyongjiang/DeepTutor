"""The Course Map importer: what it matches, and what it refuses to invent.

The script is the only writer of ``course_map.json``, and everything downstream
(a whole page of lecture links) depends on two things it can quietly get wrong:

* pairing a course bundle with its Space — the migration named Spaces after the
  course but with a description appended ("UC Berkeley CS294 · Advanced LLM
  Agents") while the bundle calls itself "UC Berkeley CS294/194-280";
* translating the browser sync snapshot's states into the two vocabularies the
  API validates, without upgrading a paper the learner never opened into "read".
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest


def _load():
    module_path = (
        Path(__file__).resolve().parents[2] / "scripts" / "import_study_space_course_map.py"
    )
    module_name = "import_study_space_course_map_under_test"
    sys.modules.pop(module_name, None)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


importer = _load()


def space(workspace_id: str, display_name: str) -> "importer.Space":
    return importer.Space(
        workspace_id=workspace_id,
        display_name=display_name,
        kind="workspace",
        host_root=Path("/tmp") / workspace_id,
        data_dir=Path("/tmp") / workspace_id / "workspace",
    )


# --------------------------------------------------------------------------- #
# Space lookup
# --------------------------------------------------------------------------- #


def test_space_matches_the_course_name_the_migration_decorated() -> None:
    spaces = [
        space("ws_berkeley", "UC Berkeley CS294 · Advanced LLM Agents"),
        space("ws_cmu", "CMU 11-768 · LLM Agents"),
        space("ws_cs336", "Stanford CS336 · Language Modeling from Scratch"),
    ]

    assert importer.match_space(spaces, "CMU 11-768").workspace_id == "ws_cmu"
    assert importer.match_space(spaces, "Stanford CS336").workspace_id == "ws_cs336"
    # The bundle's own name carries a "/194-280" the Space's name does not.
    assert importer.match_space(spaces, "UC Berkeley CS294/194-280").workspace_id == "ws_berkeley"


def test_space_lookup_prefers_an_exact_name_over_a_shared_university() -> None:
    spaces = [
        space("ws_a", "Stanford CS336 · Language Modeling from Scratch"),
        space("ws_b", "Stanford CS224N"),
    ]

    assert importer.match_space(spaces, "Stanford CS224N").workspace_id == "ws_b"
    assert importer.match_space(spaces, "Stanford") is None


def test_lecture_labels_are_read_from_the_prefix_only() -> None:
    assert importer.lecture_of_label("L01 · 什么是智能体") == 1
    assert importer.lecture_of_label("L9 · 强化学习") == 9
    assert importer.lecture_of_label("Lecture 01") is None
    assert importer.lecture_of_label("L01") == 1


# --------------------------------------------------------------------------- #
# course bundle -> course_map
# --------------------------------------------------------------------------- #

COURSE = {
    "meta": {
        "slug": "demo",
        "name": "DEMO 101",
        "title": "Agents",
        "semester": "Fall 2026",
        "generatedAt": "2026-10-23",
    },
    "course": {"url": "https://example.test/"},
    "modules": [{"zh": "导论", "en": "Intro", "lectures": [1]}],
    "lectures": [
        {
            "n": 1,
            "title": "Course Overview",
            "zh": "课程概览",
            "module": "Intro",
            "date": "2026-08-25",
            "youtube": "https://youtu.be/demo",
            "videos": {
                "zh": {"url": "https://b23.tv/demo", "seconds": 3600, "title": "中文配音"},
                "en": None,
            },
            "slides": {
                "label": "Lecture 1 slides",
                "path": "demo/lectures/Lecture-01/slides/Lecture-01.pdf",
                "url": "https://example.test/slides/01.pdf",
                "pages": 39,
            },
            "outline": [
                {"p": 1, "section": "", "title": "What Are Agents?"},
                {"p": 2, "section": "Intro", "title": "Capabilities"},
            ],
            "readings": [
                {
                    "id": "abc123",
                    "sha": "abc123def4567890",
                    "label": "ReAct",
                    "type": "pdf",
                    "group": "readings",
                    "path": "demo/lectures/Lecture-01/readings/ReAct.pdf",
                    "pages": 33,
                    "url": "https://arxiv.org/abs/2210.03629",
                },
                {
                    "id": "abc123",
                    "sha": "abc123def4567890",
                    "label": "ReAct (again)",
                    "type": "pdf",
                    "group": "references",
                    "path": "demo/lectures/Lecture-01/readings/ReAct.pdf",
                },
                {
                    "id": "web-only",
                    "label": "Blog post",
                    "type": "web",
                    "group": "references",
                    "url": "https://example.test/blog",
                },
            ],
            "concepts": ["agent-loop"],
            "checks": [{"done": True, "text": "看完视频"}],
            "quizCount": 6,
        }
    ],
    "clusters": {
        "base": {"zh": "基础", "en": "Foundations", "color": "#6ea8fe"},
        "cap": {"zh": "能力", "en": "Capabilities", "color": "#4dd4ac"},
    },
    "concepts": [
        {
            "id": "agent-loop",
            "zh": "智能体循环",
            "en": "Agent Loop",
            "cluster": "base",
            "clusterZh": "基础",
            "lecture": 1,
            "def": "观察→行动。",
            "why": "后面每一讲都在补它的某一段。",
            "pre": [],
            "vs": ["tool-use"],
            "pages": [{"p": 15, "score": 6}, {"p": 14, "score": 5}],
        },
        {
            "id": "tool-use",
            "zh": "工具调用",
            "en": "Tool Use",
            "cluster": "cap",
            "lecture": 2,
            "def": "调用外部能力。",
            "why": "循环里最危险的一段。",
            "pre": ["agent-loop"],
            "vs": ["agent-loop", "ghost"],
        },
    ],
    "quiz": [{"id": "q1", "lecture": 1}, {"id": "q2", "lecture": 1}],
}


def build(matching: "importer.Matching | None" = None) -> dict:
    return importer.build_course_map(
        "demo",
        COURSE,
        matching or importer.Matching(),
        Path("/src"),
        Path("/src-root"),
        "/app/data/user/workspaces/ws_demo/.deeptutor/data/user/workspace/courses",
        {1: "/app/data/.../courses/slides/L01.pdf"},
    )


def test_lecture_carries_the_deck_the_outline_and_the_video() -> None:
    lecture = build()["lectures"][0]

    assert lecture["slides"]["pages"] == 39
    assert lecture["slides"]["path"].endswith("slides/L01.pdf")
    assert [row["p"] for row in lecture["slides"]["outline"]] == [1, 2]
    assert lecture["videos"]["youtube"] == "https://youtu.be/demo"
    assert lecture["videos"]["zh"]["seconds"] == 3600
    assert lecture["videos"]["en"] is None
    assert lecture["checks"] == [{"id": "check-0", "label": "看完视频", "done": True}]
    # Counted from the question list, not trusted from the source's own tally.
    assert lecture["quiz_count"] == 2


def test_readings_keep_one_row_per_paper_and_mark_optional_ones() -> None:
    readings = build()["lectures"][0]["readings"]

    # The same paper listed twice in one lecture is one row, and the required
    # listing wins: a paper cannot be both required and optional.
    assert [row["id"] for row in readings] == ["abc123def4567890", "web-only"]
    assert readings[0]["required"] is True
    assert readings[1]["required"] is False
    assert readings[1]["reading_material_id"] == ""


def test_concepts_carry_their_page_only_for_their_own_lecture() -> None:
    matching = importer.Matching()
    built = build(matching)

    concept = built["lectures"][0]["concepts"][0]
    assert concept["definition"] == "观察→行动。"
    assert concept["page"] == 15


def test_matched_native_ids_are_written_per_lecture() -> None:
    matching = importer.Matching(
        mastery={1: "topic_demo"},
        practice={1: 7},
        notebook="nb_demo",
    )
    matching.reading.collections[1] = "rw_demo"
    matching.reading.by_filename["ReAct.pdf"] = "material_demo"
    matching.reading.collection_of["material_demo"] = "rw_demo"

    lecture = build(matching)["lectures"][0]
    assert lecture["mastery_topic_id"] == "topic_demo"
    assert lecture["practice_category_id"] == 7
    assert lecture["notebook_id"] == "nb_demo"
    assert lecture["readings"][0]["reading_material_id"] == "material_demo"
    assert lecture["readings"][0]["reading_workspace_id"] == "rw_demo"


def test_slides_are_matched_by_filename_and_can_stay_unmatched() -> None:
    matching = importer.Matching()
    matching.reading.by_filename["Lecture-01.pdf"] = "material_slides"
    matching.reading.collection_of["material_slides"] = "rw_slides"
    assert build(matching)["lectures"][0]["slides"]["reading_material_id"] == "material_slides"

    matching.reading.by_filename.pop("Lecture-01.pdf")
    assert build(matching)["lectures"][0]["slides"]["reading_material_id"] == ""


def test_dry_run_slide_plan_only_lists_files_that_exist(tmp_path: Path) -> None:
    deck = tmp_path / "demo" / "lectures" / "Lecture-01" / "slides" / "Lecture-01.pdf"
    deck.parent.mkdir(parents=True)
    deck.write_bytes(b"%PDF-1.4")

    plan = importer.slide_plan(COURSE, tmp_path, tmp_path / "courses", "/app/data")

    assert plan == [(deck.resolve(), tmp_path / "courses" / "slides" / "L01.pdf")]

    deck.unlink()
    assert importer.slide_plan(COURSE, tmp_path, tmp_path / "courses", "/app/data") == []


# --------------------------------------------------------------------------- #
# sync snapshot -> progress
# --------------------------------------------------------------------------- #


def test_progress_translates_the_browser_states_it_knows() -> None:
    personal = {
        "lectures": {
            "1": {"status": "done", "watched": True, "slides": True, "notes": False},
            "2": {"status": "blocked"},
            "3": {"status": "watched-only"},  # unknown state must not become "done"
        },
        "papers": {
            "abc123": {"status": "skim", "rating": 4},
            "web-only": {"status": "skip"},
            "nope": {"status": "read", "rating": 9},
        },
    }
    course = {
        "lectures": [
            {"n": 1, "readings": [{"id": "abc123", "sha": "abc123def4567890"}]},
            {"n": 2, "readings": []},
            {"n": 3, "readings": []},
        ],
        "quiz": [],
    }

    progress = importer.build_progress(course, personal)

    assert progress["lectures"]["1"] == {
        **progress["lectures"]["1"],
        "status": "done",
        "watched": True,
        "slides": True,
        "notes": False,
    }
    assert progress["lectures"]["2"]["status"] == "blocked"
    assert progress["lectures"]["3"]["status"] == "new"
    # Keyed by the id the course map uses, so the PATCH route finds the paper.
    assert progress["papers"]["abc123def4567890"]["status"] == "read"
    assert progress["papers"]["abc123def4567890"]["rating"] == 4
    assert progress["papers"]["web-only"]["status"] == "skip"
    assert progress["papers"]["nope"]["rating"] == 0


def test_progress_skips_lectures_the_course_does_not_have() -> None:
    progress = importer.build_progress(
        {"lectures": [{"n": 1}], "quiz": []},
        {"lectures": {"1": {"status": "done"}, "99": {"status": "done"}}},
    )

    assert set(progress["lectures"]) == {"1"}


def test_course_bundle_is_read_from_the_generated_javascript(tmp_path: Path) -> None:
    payload = tmp_path / "demo.js"
    payload.write_text(
        "window.SH_COURSE_DATA = window.SH_COURSE_DATA || {};\n"
        'window.SH_COURSE_DATA["demo"] = ' + json.dumps(COURSE) + ";\n",
        encoding="utf-8",
    )

    loaded = importer.load_course_bundle(payload)

    assert loaded["meta"]["slug"] == "demo"
    assert len(loaded["lectures"]) == 1


def test_a_bundle_without_the_payload_fails_loudly(tmp_path: Path) -> None:
    broken = tmp_path / "broken.js"
    broken.write_text("window.nothing = 1;", encoding="utf-8")

    with pytest.raises(ValueError):
        importer.load_course_bundle(broken)


# --------------------------------------------------------------------------- #
# concept graph
# --------------------------------------------------------------------------- #


def test_clusters_keep_the_declaration_order_and_their_colours() -> None:
    built = build()

    assert list(built["clusters"]) == ["base", "cap"]
    assert built["clusters"]["base"] == {
        "zh": "基础",
        "en": "Foundations",
        "color": "#6ea8fe",
        "order": 0,
    }
    assert built["clusters"]["cap"]["order"] == 1


def test_an_explicit_cluster_order_wins() -> None:
    course = json.loads(json.dumps(COURSE))
    course["clusters"]["base"]["order"] = 5

    built = importer.build_course_map(
        "demo", course, importer.Matching(), Path("/src"), Path("/src-root"), "", {}
    )

    assert {key: row["order"] for key, row in built["clusters"].items()} == {
        "base": 5,
        "cap": 1,
    }


def test_concepts_carry_both_edge_kinds_and_their_slide_pages() -> None:
    concepts = {row["id"]: row for row in build()["concepts"]}

    agent = concepts["agent-loop"]
    assert agent["cluster"] == "base"
    assert agent["cluster_zh"] == "基础"
    assert agent["lecture"] == 1
    # Ranked page rows flatten to plain page numbers, best match first.
    assert agent["pages"] == [15, 14]
    assert agent["why"] == "后面每一讲都在补它的某一段。"
    assert agent["vs"] == ["tool-use"]
    assert agent["pre"] == []

    tool = concepts["tool-use"]
    # The band's own name is the fallback when the concept does not repeat it.
    assert tool["cluster_zh"] == "能力"
    assert tool["pre"] == ["agent-loop"]
    assert tool["pages"] == []


def test_lecture_concepts_keep_their_first_page_and_edges() -> None:
    concept = build()["lectures"][0]["concepts"][0]

    assert concept["page"] == 15
    assert concept["pages"] == [15, 14]
    assert concept["cluster"] == "base"
    assert concept["vs"] == ["tool-use"]


def test_graph_edges_are_deduplicated_the_way_the_api_counts_them() -> None:
    built = build()

    assert importer.graph_edges(built) == (1, 1)

    built["concepts"][0]["pre"] = ["tool-use"]
    built["concepts"][1]["pre"] = ["agent-loop"]
    # Both ends name the same confusable pair, and only one edge may be drawn.
    assert importer.graph_edges(built) == (2, 1)


def test_sync_levels_seed_concept_mastery_with_bounds() -> None:
    course = {"concepts": [{"id": "agent-loop"}, {"id": "tool-use"}], "lectures": [], "quiz": []}
    personal = {
        "concepts": {
            "agent-loop": {"level": 2, "due": 1},
            "tool-use": {"level": 7},
            "ghost": {"level": 1},
            "other": {"level": True},
        }
    }

    progress = importer.build_progress(course, personal)

    # Only concepts the course has, only levels on the 0..3 ladder.
    assert set(progress["concepts"]) == {"agent-loop"}
    assert progress["concepts"]["agent-loop"]["level"] == 2
    assert progress["concepts"]["agent-loop"]["updated_at"]


def test_concept_levels_keep_zero_and_ignore_missing_rows() -> None:
    course = {"concepts": [{"id": "agent-loop"}], "lectures": [], "quiz": []}

    progress = importer.build_progress(course, {"concepts": {"agent-loop": {"level": 0}}})

    assert progress["concepts"]["agent-loop"]["level"] == 0
    assert importer.build_progress(course, {})["concepts"] == {}


def _space_catalog(data_root: Path) -> Path:
    """A data root whose only Space is the one DEMO 101 belongs to."""
    catalog = data_root / "user" / ".runtime" / "workspaces.sqlite3"
    catalog.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(catalog)
    try:
        connection.execute("create table workspaces (id text primary key, payload text)")
        connection.execute(
            "insert into workspaces values (?, ?)",
            (
                "ws_demo",
                json.dumps(
                    {
                        "path": "/app/data/user/workspaces/ws_demo",
                        "kind": "workspace",
                        "display_name": "DEMO 101 · Agents",
                    }
                ),
            ),
        )
        connection.commit()
    finally:
        connection.close()
    workspace = data_root / "user" / "workspaces" / "ws_demo"
    (workspace / ".deeptutor" / "data" / "user" / "workspace").mkdir(parents=True)
    return workspace


def test_dry_run_reports_the_concept_graph_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "viewer" / "data"
    source.mkdir(parents=True)
    (source / "demo.js").write_text(
        'window.SH_COURSE_DATA["demo"] = ' + json.dumps(COURSE) + ";\n", encoding="utf-8"
    )
    data_root = tmp_path / "data"
    workspace = _space_catalog(data_root)
    sync = tmp_path / "sync.json"
    sync.write_text(
        json.dumps({"courses": {"demo": {"concepts": {"agent-loop": {"level": 2}}}}}),
        encoding="utf-8",
    )

    code = importer.main(
        [
            "--source-dir",
            str(source),
            "--data-root",
            str(data_root),
            "--sync-file",
            str(sync),
            "--dry-run",
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert "preEdges" in out
    assert "vsEdges" in out
    assert "syncedLevels" in out
    assert "concept graph: 2 clusters · 2 concepts · 1 pre edges · 1 vs edges" in out
    assert not (workspace / ".deeptutor" / "data" / "user" / "workspace" / "courses").exists()


def test_apply_writes_the_graph_and_seeds_mastery_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "viewer" / "data"
    source.mkdir(parents=True)
    (source / "demo.js").write_text(
        'window.SH_COURSE_DATA["demo"] = ' + json.dumps(COURSE) + ";\n", encoding="utf-8"
    )
    data_root = tmp_path / "data"
    _space_catalog(data_root)
    sync = tmp_path / "sync.json"
    sync.write_text(
        json.dumps({"courses": {"demo": {"concepts": {"agent-loop": {"level": 3, "due": 1}}}}}),
        encoding="utf-8",
    )
    courses = data_root / "user" / "workspaces" / "ws_demo" / ".deeptutor" / "data" / "user"
    courses = courses / "workspace" / "courses"
    argv = [
        "--source-dir",
        str(source),
        "--data-root",
        str(data_root),
        "--sync-file",
        str(sync),
        "--apply",
    ]

    assert importer.main(argv) == 0
    capsys.readouterr()
    course_map = json.loads((courses / "course_map.json").read_text(encoding="utf-8"))
    progress = json.loads((courses / "course_progress.json").read_text(encoding="utf-8"))

    assert list(course_map["clusters"]) == ["base", "cap"]
    assert [row["id"] for row in course_map["concepts"]] == ["agent-loop", "tool-use"]
    assert progress["concepts"] == {
        "agent-loop": {**progress["concepts"]["agent-loop"], "level": 3}
    }

    # A second run must not overwrite the learner's own levels.
    progress["concepts"]["agent-loop"]["level"] = 1
    (courses / "course_progress.json").write_text(json.dumps(progress), encoding="utf-8")
    assert importer.main(argv) == 0
    capsys.readouterr()
    kept = json.loads((courses / "course_progress.json").read_text(encoding="utf-8"))
    assert kept["concepts"]["agent-loop"]["level"] == 1

    # Unless the operator asks for the snapshot to be restored.
    assert importer.main([*argv, "--overwrite-progress"]) == 0
    restored = json.loads((courses / "course_progress.json").read_text(encoding="utf-8"))
    assert restored["concepts"]["agent-loop"]["level"] == 3
