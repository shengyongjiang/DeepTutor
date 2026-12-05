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
    "concepts": [
        {
            "id": "agent-loop",
            "zh": "智能体循环",
            "en": "Agent Loop",
            "lecture": 1,
            "def": "观察→行动。",
            "pages": [{"p": 15, "score": 6}, {"p": 14, "score": 5}],
        }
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
