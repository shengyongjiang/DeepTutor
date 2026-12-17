"""Course Map: the per-Space course document plus the learner's own progress.

Two invariants are worth more than any single endpoint behaviour, because both
fail silently and take a day of study with them:

1. an ordinary Space — one that never ran the importer — must answer
   ``{"configured": false}`` instead of an error, since the sidebar asks every
   Space and one broken Space must not make the workspace look broken;
2. a progress write must merge into the stored document rather than replace it,
   so toggling one checkbox cannot drop the star rating saved a second earlier.

The router is driven through real ASGI routes against real files under a
temporary ``DEEPTUTOR_HOME``: what matters is what lands on disk, not what the
handler returned.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

pytest.importorskip("fastapi")

from deeptutor.api.routers import course_map as course_map_router
from deeptutor.services.course_map import (
    ConceptProgressUpdate,
    CourseMap,
    CourseMapStore,
    CourseProgress,
    LectureProgressUpdate,
    PaperProgressUpdate,
    cluster_rows,
    concept_graph,
    course_map_dir,
    course_md_dir,
    course_progress_path,
    progress_stats,
)
from deeptutor.services.path_service import PathService

COURSE: dict[str, Any] = {
    "schema_version": 1,
    "slug": "demo-course",
    "name": "DEMO 101",
    "title": "Agents",
    "semester": "Fall 2026",
    "course_url": "https://example.test/demo",
    "source_roots": [],
    "modules": [
        {"id": "m1", "name": "导论", "name_en": "Intro", "lectures": [1, 2]},
        {"id": "m2", "name": "进阶", "name_en": "Advanced", "lectures": [3]},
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
                "zh": {"url": "https://b23.tv/demo1", "seconds": 3600, "title": "中文"},
                "en": {"url": "https://b23.tv/demo1en", "seconds": 4200},
            },
            "slides": {
                "label": "Lecture 1 slides",
                "pages": 39,
                "path": "",
                "url": "https://example.test/slides/01.pdf",
                "reading_workspace_id": "rw_demo_1",
                "reading_material_id": "material_demo_1",
                "outline": [{"p": 1, "section": "", "title": "What Are Agents?"}],
            },
            "readings": [
                {
                    "id": "demo-paper-1",
                    "label": "ReAct",
                    "type": "pdf",
                    "required": True,
                    "pages": 33,
                    "url": "https://arxiv.org/abs/2210.03629",
                },
                {
                    "id": "demo-paper-2",
                    "label": "Reference list",
                    "type": "web",
                    "required": False,
                },
            ],
            "concepts": [
                {
                    "id": "agent-loop",
                    "name": "Agent Loop",
                    "zh": "智能体循环",
                    "def": "观察→行动.",
                    "page": 3,
                }
            ],
            "checks": [{"id": "video", "label": "看完视频"}],
            "mastery_topic_id": "topic_demo_1",
            "practice_category_id": 7,
            "quiz_count": 6,
            "notebook_id": "nb_demo",
            "importer_extra": {"kept": True},
        },
        {
            "n": 2,
            "title": "Tool Use",
            "zh": "工具使用",
            "module": "Intro",
            "date": "2026-09-08",
            "slides": {"pages": 0},
            "readings": [],
        },
        {
            "n": 3,
            "title": "Planning",
            "zh": "规划",
            "module": "Advanced",
            "date": "2026-09-15",
            "slides": {"pages": 20, "path": ""},
            "readings": [],
        },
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
            "cluster_zh": "基础",
            "lecture": 1,
            "pages": [3, 4],
            "definition": "观察→行动。",
            "why": "后面每一讲都在补它的某一段。",
            "pre": [],
            "vs": ["tool-use"],
        },
        {
            "id": "tool-use",
            "zh": "工具调用",
            "en": "Tool Use",
            "cluster": "cap",
            "lecture": 2,
            # The source bundle stores ranked rows; both shapes must read.
            "pages": [{"p": 7, "score": 4}],
            "definition": "调用外部能力。",
            "why": "循环里最危险的一段。",
            "pre": ["agent-loop"],
            "vs": ["agent-loop", "ghost"],
        },
        {
            "id": "planner",
            "zh": "规划",
            "en": "Planner",
            "cluster": "cap",
            "lecture": 3,
            "pages": [9],
            "definition": "先想再做。",
            "why": "长任务的地图。",
            "pre": ["tool-use", "ghost"],
        },
    ],
}


@pytest.fixture
def store(monkeypatch, tmp_path: Path) -> CourseMapStore:
    monkeypatch.setenv("DEEPTUTOR_HOME", str(tmp_path))
    PathService.reset_instance()
    resolved = CourseMapStore()
    resolved.directory.mkdir(parents=True, exist_ok=True)
    yield resolved
    PathService.reset_instance()


@pytest.fixture
def client(store: CourseMapStore) -> TestClient:
    app = FastAPI()
    app.include_router(course_map_router.router, prefix="/api/course-map")
    with TestClient(app) as test_client:
        yield test_client


def write_map(store: CourseMapStore, document: dict[str, Any] = COURSE) -> None:
    store.map_path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- #
# store
# --------------------------------------------------------------------------- #


def test_a_space_without_an_import_is_unconfigured(store: CourseMapStore) -> None:
    assert store.course_map() is None
    assert not course_map_dir().joinpath("course_map.json").exists()


def test_unknown_keys_survive_a_reload(store: CourseMapStore) -> None:
    document = dict(COURSE, importer_note="keep me")
    write_map(store, document)

    reloaded = store.course_map()
    assert reloaded is not None
    assert reloaded.schema_version == 1
    # The importer may know a field before the UI does; a read must not drop it.
    assert json.loads(store.map_path.read_text(encoding="utf-8"))["importer_note"] == "keep me"


def test_a_corrupt_course_map_reads_as_unconfigured(store: CourseMapStore) -> None:
    store.map_path.write_text("{not json", encoding="utf-8")

    assert store.course_map() is None


def test_lecture_progress_merges_instead_of_replacing(store: CourseMapStore) -> None:
    write_map(store)
    store.update_lecture(1, LectureProgressUpdate(status="doing"))
    store.update_lecture(1, LectureProgressUpdate(watched=True))

    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["lectures"]["1"]["status"] == "doing"
    assert saved["lectures"]["1"]["watched"] is True
    assert saved["lectures"]["1"]["slides"] is False
    assert saved["schema_version"] == 1
    assert saved["updated_at"]


def test_paper_progress_keeps_status_and_rating_apart(store: CourseMapStore) -> None:
    write_map(store)
    store.update_paper("demo-paper-1", PaperProgressUpdate(rating=4))
    store.update_paper("demo-paper-1", PaperProgressUpdate(status="reread"))

    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["papers"]["demo-paper-1"]["rating"] == 4
    assert saved["papers"]["demo-paper-1"]["status"] == "reread"


# --------------------------------------------------------------------------- #
# views
# --------------------------------------------------------------------------- #


def test_progress_percent_counts_done_over_total() -> None:
    course = CourseMap.model_validate(COURSE)
    progress = CourseProgress.model_validate(
        {
            "lectures": {
                "1": {"status": "done", "watched": True, "slides": True},
                "2": {"status": "blocked"},
            }
        }
    )

    stats = progress_stats(course, progress)
    assert stats["total"] == 3
    assert stats["done"] == 1
    assert stats["blocked"] == 1
    assert stats["new"] == 1
    assert stats["watched"] == 1
    assert stats["slides"] == 1
    assert stats["percent"] == 33


# --------------------------------------------------------------------------- #
# routes
# --------------------------------------------------------------------------- #


def test_get_course_map_without_an_import(client: TestClient) -> None:
    response = client.get("/api/course-map")

    assert response.status_code == 200
    assert response.json() == {"configured": False}


def test_get_course_map_merges_course_and_progress(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    store.update_lecture(1, LectureProgressUpdate(status="done", watched=True))

    body = client.get("/api/course-map").json()

    assert body["configured"] is True
    assert body["course"]["name"] == "DEMO 101"
    assert body["stats"] == {
        "lectures": 3,
        "slide_pages": 59,
        "papers": 2,
        "quiz": 6,
        "concepts": 1,
    }
    assert body["progress"]["done"] == 1
    assert body["progress"]["percent"] == 33
    assert [row["n"] for row in body["lectures"]] == [1, 2, 3]
    first = body["lectures"][0]
    assert first["status"] == "done"
    assert first["video_url"] == "https://www.youtube.com/watch?v=demo1"
    assert first["video_seconds"] == 4200
    assert first["has_slides"] is True
    assert first["readings_required"] == 1
    assert body["lectures"][1]["has_slides"] is False


def test_get_lecture_returns_the_hub(store: CourseMapStore, client: TestClient) -> None:
    write_map(store)
    store.update_paper("demo-paper-1", PaperProgressUpdate(rating=5))

    body = client.get("/api/course-map/lectures/1").json()

    lecture = body["lecture"]
    assert lecture["n"] == 1
    assert lecture["slides"]["outline"][0]["title"] == "What Are Agents?"
    assert lecture["mastery_topic_id"] == "topic_demo_1"
    assert lecture["quiz_count"] == 6
    readings = {row["id"]: row for row in lecture["readings"]}
    assert readings["demo-paper-1"]["rating"] == 5
    assert readings["demo-paper-1"]["paper_status"] == "unread"
    assert readings["demo-paper-2"]["required"] is False
    assert body["navigation"] == {"total": 3, "previous": None, "next": 2}
    # An importer-only field stays visible; the API is not a schema trap.
    assert lecture["importer_extra"] == {"kept": True}


def test_unknown_lecture_and_paper_are_404(store: CourseMapStore, client: TestClient) -> None:
    write_map(store)

    assert client.get("/api/course-map/lectures/99").status_code == 404
    assert (
        client.patch("/api/course-map/papers/nope/progress", json={"rating": 3}).status_code == 404
    )


def test_patch_lecture_progress_persists_and_refuses_empty(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)

    response = client.patch(
        "/api/course-map/lectures/2/progress", json={"status": "blocked", "slides": True}
    )
    assert response.status_code == 200
    assert response.json()["progress"]["status"] == "blocked"
    assert response.json()["progress"]["slides"] is True

    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["lectures"]["2"]["status"] == "blocked"

    # Nothing to merge is a client bug, not a no-op write.
    assert client.patch("/api/course-map/lectures/2/progress", json={}).status_code == 422
    assert (
        client.patch("/api/course-map/lectures/2/progress", json={"status": "nope"}).status_code
        == 422
    )


def test_patch_paper_progress_validates_the_rating(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)

    ok = client.patch(
        "/api/course-map/papers/demo-paper-1/progress", json={"rating": 3, "status": "read"}
    )
    assert ok.status_code == 200
    assert ok.json()["progress"] == {
        **ok.json()["progress"],
        "rating": 3,
        "status": "read",
    }

    assert (
        client.patch("/api/course-map/papers/demo-paper-1/progress", json={"rating": 9}).status_code
        == 422
    )
    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["papers"]["demo-paper-1"]["rating"] == 3


def test_slides_pdf_is_served_only_from_the_importer_roots(
    store: CourseMapStore, client: TestClient, tmp_path: Path
) -> None:
    root = tmp_path / "course-source"
    root.mkdir()
    deck = root / "Lecture-01.pdf"
    deck.write_bytes(b"%PDF-1.4 demo")
    outside = tmp_path / "elsewhere.pdf"
    outside.write_bytes(b"%PDF-1.4 secret")

    inside = json.loads(json.dumps(COURSE))
    inside["source_roots"] = [str(root)]
    inside["lectures"][0]["slides"]["path"] = str(deck)
    write_map(store, inside)

    response = client.get("/api/course-map/lectures/1/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"

    # A document edited to point outside the roots must not become a file read.
    escaped = json.loads(json.dumps(inside))
    escaped["lectures"][0]["slides"]["path"] = str(outside)
    write_map(store, escaped)
    assert client.get("/api/course-map/lectures/1/pdf").status_code == 404

    # ... and neither must a traversal that only looks confined.
    traversal = json.loads(json.dumps(inside))
    traversal["lectures"][0]["slides"]["path"] = str(root / ".." / "elsewhere.pdf")
    write_map(store, traversal)
    assert client.get("/api/course-map/lectures/1/pdf").status_code == 404


# --------------------------------------------------------------------------- #
# concept graph
# --------------------------------------------------------------------------- #


def concept_by_id(body: dict[str, Any], concept_id: str) -> dict[str, Any]:
    return next(row for row in body["concepts"] if row["id"] == concept_id)


def test_concept_graph_without_an_import_reports_unconfigured(client: TestClient) -> None:
    response = client.get("/api/course-map/concepts")

    assert response.status_code == 200
    assert response.json() == {"configured": False}


def test_concept_graph_orders_bands_and_concepts(store: CourseMapStore, client: TestClient) -> None:
    write_map(store)

    body = client.get("/api/course-map/concepts").json()

    assert body["configured"] is True
    assert body["course"]["name"] == "DEMO 101"
    # Declared order, with the colour the course chose.
    assert body["clusters"][0] == {
        "id": "base",
        "zh": "基础",
        "en": "Foundations",
        "color": "#6ea8fe",
        "order": 0,
    }
    assert [row["id"] for row in body["clusters"]] == ["base", "cap"]
    # Bands first, then lecture order inside a band.
    assert [row["id"] for row in body["concepts"]] == ["agent-loop", "tool-use", "planner"]
    assert [row["level"] for row in body["concepts"]] == [0, 0, 0]
    assert body["stats"] == {"total": 3, "levels": [3, 0, 0, 0], "pre_edges": 2, "vs_edges": 1}


def test_concept_graph_dedupes_confusable_pairs_and_drops_dangling_ids(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)

    body = client.get("/api/course-map/concepts").json()

    edges = body["edges"]
    assert [row for row in edges if row["kind"] == "vs"] == [
        {"source": "agent-loop", "target": "tool-use", "kind": "vs"}
    ]
    assert {(row["source"], row["target"]) for row in edges if row["kind"] == "pre"} == {
        ("agent-loop", "tool-use"),
        ("tool-use", "planner"),
    }
    # A confusable id the course does not have is a typo in the source bundle,
    # not a chip the drawer could open.
    assert concept_by_id(body, "tool-use")["vs"] == ["agent-loop"]
    assert concept_by_id(body, "planner")["pre"] == ["tool-use"]


def test_concept_graph_enriches_each_concept_from_its_lecture(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    store.update_lecture(2, LectureProgressUpdate(status="blocked"))

    body = client.get("/api/course-map/concepts").json()

    first = concept_by_id(body, "agent-loop")
    assert first["lecture"] == 1
    assert first["lecture_title"] == "课程概览"
    assert first["lecture_status"] == "new"
    assert first["mastery_topic_id"] == "topic_demo_1"
    # Immersive Reading is the primary jump; this names the deck for the
    # secondary "original PDF" action.
    assert first["reading_workspace_id"] == "rw_demo_1"
    assert first["reading_material_id"] == "material_demo_1"
    assert first["has_raw_pdf"] is False
    assert first["pages"] == [3, 4]
    assert first["why"] == "后面每一讲都在补它的某一段。"

    tool = concept_by_id(body, "tool-use")
    assert tool["lecture_status"] == "blocked"
    # A cluster with no per-concept label falls back to its band's name, and
    # ranked page rows flatten to plain page numbers.
    assert tool["cluster_zh"] == "能力"
    assert tool["pages"] == [7]


def test_concept_graph_offers_the_raw_pdf_only_when_it_is_reachable(
    store: CourseMapStore, client: TestClient, tmp_path: Path
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    deck = root / "L01.pdf"
    deck.write_bytes(b"%PDF-1.4 demo")
    document = json.loads(json.dumps(COURSE))
    document["source_roots"] = [str(root)]
    document["lectures"][0]["slides"]["path"] = str(deck)
    write_map(store, document)

    body = client.get("/api/course-map/concepts").json()

    assert concept_by_id(body, "agent-loop")["has_raw_pdf"] is True
    # A concept on a lecture with no deck recorded cannot offer the fallback.
    assert concept_by_id(body, "tool-use")["has_raw_pdf"] is False


def test_concept_graph_falls_back_to_the_per_lecture_rows(
    store: CourseMapStore, client: TestClient
) -> None:
    old = json.loads(json.dumps(COURSE))
    old.pop("clusters")
    old.pop("concepts")
    write_map(store, old)

    body = client.get("/api/course-map/concepts").json()

    # A map written before the graph existed still draws something.
    assert [row["id"] for row in body["concepts"]] == ["agent-loop"]
    concept = body["concepts"][0]
    assert concept["lecture"] == 1
    assert concept["pages"] == [3]
    assert concept["level"] == 0
    assert body["edges"] == []
    assert body["clusters"] == []


def test_cluster_order_follows_the_declared_order() -> None:
    document = json.loads(json.dumps(COURSE))
    document["clusters"] = {
        "cap": {"zh": "能力", "order": 0},
        "base": {"zh": "基础", "order": 1},
        "extra": {"zh": "未使用"},
    }
    course = CourseMap.model_validate(document)
    concepts = [row for row in course.concepts]

    rows = cluster_rows(course, concepts)

    assert [row["id"] for row in rows] == ["cap", "base", "extra"]
    assert [row["order"] for row in rows] == [0, 1, 2]


def test_concept_levels_merge_into_the_graph(store: CourseMapStore) -> None:
    write_map(store)
    store.update_concept("tool-use", ConceptProgressUpdate(level=2))

    progress = store.progress()
    body = concept_graph(CourseMap.model_validate(COURSE), progress)

    assert concept_by_id(body, "tool-use")["level"] == 2
    assert body["stats"]["levels"] == [2, 0, 1, 0]


# --------------------------------------------------------------------------- #
# concept progress route
# --------------------------------------------------------------------------- #


def test_patch_concept_progress_merges_and_returns_the_new_stats(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    store.update_lecture(1, LectureProgressUpdate(status="doing", watched=True))

    response = client.patch("/api/course-map/concepts/tool-use/progress", json={"level": 2})

    assert response.status_code == 200
    body = response.json()
    assert body["concept"]["id"] == "tool-use"
    assert body["concept"]["level"] == 2
    assert body["progress"] == {"level": 2, "updated_at": body["progress"]["updated_at"]}
    assert body["stats"] == {"total": 3, "levels": [2, 0, 1, 0], "pre_edges": 2, "vs_edges": 1}

    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["concepts"]["tool-use"]["level"] == 2
    # The lecture's own progress and the schema survive a concept write.
    assert saved["lectures"]["1"]["status"] == "doing"
    assert saved["lectures"]["1"]["watched"] is True
    assert saved["schema_version"] == 1


def test_patch_concept_progress_keeps_the_other_concepts(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    client.patch("/api/course-map/concepts/agent-loop/progress", json={"level": 3})
    client.patch("/api/course-map/concepts/tool-use/progress", json={"level": 0})

    saved = json.loads(course_progress_path().read_text(encoding="utf-8"))
    assert saved["concepts"]["agent-loop"]["level"] == 3
    assert saved["concepts"]["tool-use"]["level"] == 0


def test_patch_concept_progress_refuses_unknown_concepts_and_bad_levels(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)

    assert (
        client.patch("/api/course-map/concepts/nope/progress", json={"level": 1}).status_code == 404
    )
    assert (
        client.patch("/api/course-map/concepts/tool-use/progress", json={"level": 4}).status_code
        == 422
    )
    assert (
        client.patch("/api/course-map/concepts/tool-use/progress", json={"level": -1}).status_code
        == 422
    )
    assert client.patch("/api/course-map/concepts/tool-use/progress", json={}).status_code == 422
    # A rejected write leaves no half-written progress document behind.
    assert not course_progress_path().exists()


def test_patch_concept_progress_without_a_course_is_404(client: TestClient) -> None:
    response = client.patch("/api/course-map/concepts/tool-use/progress", json={"level": 1})

    assert response.status_code == 404


def test_a_foreign_concept_level_costs_only_that_level(store: CourseMapStore) -> None:
    write_map(store)
    store.update_lecture(1, LectureProgressUpdate(status="done"))
    # A file written by a client with a longer ladder must not make the whole
    # progress document unreadable — that would look like the learner's week
    # of lecture progress had vanished.
    document = json.loads(course_progress_path().read_text(encoding="utf-8"))
    document["concepts"] = {"agent-loop": {"level": 9, "updated_at": "x"}}
    course_progress_path().write_text(json.dumps(document), encoding="utf-8")

    progress = store.progress()

    assert progress.lectures["1"].status == "done"
    assert progress.concepts["agent-loop"].level == 3


# --------------------------------------------------------------------------- #
# Markdown export
# --------------------------------------------------------------------------- #


def write_md(store: CourseMapStore, files: dict[str, str]) -> None:
    root = course_md_dir(store)
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


MD_FILES = {
    "index.md": '---\ntitle: "DEMO 101 · 课程大纲"\nslug: "demo-course"\n---\n\n# DEMO 101\n',
    "concepts.md": '---\ntitle: "DEMO 101 · 概念表"\n---\n\n# 概念表\n',
    "lectures/01.md": '---\ntitle: "L01 · 课程概览"\n---\n\n# L01 · 课程概览\n\n- 第一点\n',
    "lectures/02.md": "# L02 · 工具\n",
}


def test_markdown_listing_prefers_the_outline_then_lecture_order(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(store, dict(reversed(list(MD_FILES.items()))))

    body = client.get("/api/course-map/md").json()

    assert [row["path"] for row in body["files"]] == [
        "index.md",
        "lectures/01.md",
        "lectures/02.md",
        "concepts.md",
    ]
    # The title comes from the frontmatter when there is one, and from the H1
    # otherwise, so the page never needs a second table of names.
    assert body["files"][0]["title"] == "DEMO 101 · 课程大纲"
    assert body["files"][0]["kind"] == "outline"
    assert body["files"][1]["kind"] == "lecture"
    assert body["files"][1]["lecture"] == 1
    assert body["files"][2]["title"] == "L02 · 工具"
    assert body["files"][3]["kind"] == "concepts"


def test_markdown_file_comes_back_as_raw_text(store: CourseMapStore, client: TestClient) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))

    response = client.get("/api/course-map/md", params={"path": "lectures/01.md"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.text == MD_FILES["lectures/01.md"]


def test_a_space_without_an_export_lists_nothing_instead_of_failing(
    store: CourseMapStore, client: TestClient
) -> None:
    response = client.get("/api/course-map/md")

    assert response.status_code == 200
    assert response.json() == {"files": []}
    assert client.get("/api/course-map/md", params={"path": "index.md"}).status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "../course_map.json",
        "lectures/../../course_map.json",
        "/etc/passwd",
        "lectures/01.txt",
        "",
        "..\\course_map.json",
    ],
)
def test_markdown_reads_are_confined_to_the_export(
    store: CourseMapStore, client: TestClient, path: str
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))

    response = client.get("/api/course-map/md", params={"path": path})

    # An empty path is the listing; every other shape must not become a read.
    if path == "":
        assert response.status_code == 200
        assert "files" in response.json()
    else:
        assert response.status_code == 404


def test_a_symlink_to_the_course_map_is_not_served(
    store: CourseMapStore, client: TestClient, tmp_path: Path
) -> None:
    write_map(store)
    root = course_md_dir(store)
    root.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "secret.md"
    outside.write_text("# secret\n", encoding="utf-8")
    (root / "leak.md").symlink_to(outside)

    assert client.get("/api/course-map/md", params={"path": "leak.md"}).status_code == 404
    assert "leak.md" not in [
        row["path"] for row in client.get("/api/course-map/md").json()["files"]
    ]


# --------------------------------------------------------------------------- #
# Markdown editing and locks
# --------------------------------------------------------------------------- #


def test_markdown_file_metadata_rides_along_with_reads(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))

    listing = client.get("/api/course-map/md").json()["files"]
    index = next(row for row in listing if row["path"] == "index.md")
    assert index["locked"] is False
    assert isinstance(index["mtime"], float)
    assert index["size"] == len(MD_FILES["index.md"].encode("utf-8"))

    response = client.get("/api/course-map/md", params={"path": "index.md"})
    assert response.headers["x-course-map-locked"] == "false"
    assert float(response.headers["x-course-map-mtime"]) == pytest.approx(index["mtime"])
    assert int(response.headers["x-course-map-size"]) == index["size"]


def test_put_markdown_writes_atomically_and_keeps_the_previous_version(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))
    root = course_md_dir(store)
    before = client.get("/api/course-map/md", params={"path": "index.md"})

    response = client.put(
        "/api/course-map/md",
        json={
            "path": "index.md",
            "content": "# 新大纲\n\n第一行\n  缩进保留\n",
            "base_mtime": float(before.headers["x-course-map-mtime"]),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["path"] == "index.md"
    assert body["locked"] is False
    assert body["size"] == len("# 新大纲\n\n第一行\n  缩进保留\n".encode("utf-8"))
    assert (root / "index.md").read_text(encoding="utf-8") == "# 新大纲\n\n第一行\n  缩进保留\n"
    assert (root / "index.md.bak").read_text(encoding="utf-8") == MD_FILES["index.md"]
    # The response's new mtime is usable as the next save's base.
    second = client.put(
        "/api/course-map/md",
        json={"path": "index.md", "content": "# 第二版\n", "base_mtime": body["mtime"]},
    )
    assert second.status_code == 200
    assert (root / "index.md.bak").read_text(encoding="utf-8") == "# 新大纲\n\n第一行\n  缩进保留\n"


def test_put_markdown_rejects_a_stale_base_mtime_with_409(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))
    root = course_md_dir(store)
    before = client.get("/api/course-map/md", params={"path": "index.md"})
    base_mtime = float(before.headers["x-course-map-mtime"])
    # Another tab saves first.
    (root / "index.md").write_text("# 另一个标签页\n", encoding="utf-8")

    response = client.put(
        "/api/course-map/md",
        json={"path": "index.md", "content": "# 我的版本\n", "base_mtime": base_mtime},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "文件已被修改，请刷新"
    assert (root / "index.md").read_text(encoding="utf-8") == "# 另一个标签页\n"


def test_markdown_lock_and_unlock_are_stored_in_the_sidecar(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))
    root = course_md_dir(store)

    locked = client.post("/api/course-map/md/lock", json={"path": "index.md", "locked": True})

    assert locked.status_code == 200
    body = locked.json()
    assert body["locked"] is True
    assert body["locked_at"]
    assert body["locked_by"] == "user"
    sidecar = json.loads((root / ".locks.json").read_text(encoding="utf-8"))
    assert sidecar["index.md"]["locked"] is True
    assert sidecar["index.md"]["locked_at"] == body["locked_at"]
    assert sidecar["index.md"]["locked_by"] == "user"
    assert "locked" not in (root / "index.md").read_text(encoding="utf-8")

    listing = client.get("/api/course-map/md").json()["files"]
    assert next(row for row in listing if row["path"] == "index.md")["locked"] is True
    read = client.get("/api/course-map/md", params={"path": "index.md"})
    assert read.headers["x-course-map-locked"] == "true"

    refused = client.put(
        "/api/course-map/md",
        json={"path": "index.md", "content": "# blocked\n", "base_mtime": body["mtime"]},
    )
    assert refused.status_code in (403, 409)
    assert "锁定" in refused.json()["detail"]
    assert (root / "index.md").read_text(encoding="utf-8") == MD_FILES["index.md"]

    unlocked = client.post(
        "/api/course-map/md/lock", json={"path": "index.md", "locked": False}
    )
    assert unlocked.status_code == 200
    assert unlocked.json()["locked"] is False
    sidecar = json.loads((root / ".locks.json").read_text(encoding="utf-8"))
    assert sidecar["index.md"]["locked"] is False

    saved = client.put(
        "/api/course-map/md",
        json={"path": "index.md", "content": "# unlocked save\n", "base_mtime": unlocked.json()["mtime"]},
    )
    assert saved.status_code == 200
    assert (root / "index.md").read_text(encoding="utf-8") == "# unlocked save\n"


@pytest.mark.parametrize(
    "path",
    [
        "../course_map.json",
        "lectures/../../escape.md",
        "/etc/passwd.md",
        "lectures/01.txt",
        "",
        "..\\escape.md",
    ],
)
def test_put_markdown_rejects_unsafe_paths(
    store: CourseMapStore, client: TestClient, tmp_path: Path, path: str
) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))

    response = client.put("/api/course-map/md", json={"path": path, "content": "# nope\n"})

    assert 400 <= response.status_code < 500
    assert not (tmp_path / "escape.md").exists()


def test_put_markdown_refuses_symlink_escape_and_oversized_files(
    store: CourseMapStore, client: TestClient, tmp_path: Path
) -> None:
    write_map(store)
    root = course_md_dir(store)
    root.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "secret.md"
    outside.write_text("# secret\n", encoding="utf-8")
    (root / "leak.md").symlink_to(outside)

    escaped = client.put(
        "/api/course-map/md", json={"path": "leak.md", "content": "# overwritten\n"}
    )
    assert escaped.status_code == 400
    assert outside.read_text(encoding="utf-8") == "# secret\n"

    too_large = client.put(
        "/api/course-map/md",
        json={"path": "big.md", "content": "x" * (2 * 1024 * 1024 + 1)},
    )
    assert too_large.status_code == 413
    assert not (root / "big.md").exists()


def test_lock_rejects_unsafe_or_missing_paths(store: CourseMapStore, client: TestClient) -> None:
    write_map(store)
    write_md(store, dict(MD_FILES))

    assert (
        client.post("/api/course-map/md/lock", json={"path": "../x.md", "locked": True}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/course-map/md/lock", json={"path": "lectures/99.md", "locked": True}
        ).status_code
        == 404
    )


# --------------------------------------------------------------------------- #
# split format: wiring in JSON, prose in md/
# --------------------------------------------------------------------------- #


def _migrate_module():
    import importlib.util
    import sys

    module_path = Path(__file__).resolve().parents[2] / "scripts" / "course_map_split_migrate.py"
    name = "course_map_split_migrate_for_services"
    sys.modules.pop(name, None)
    spec = importlib.util.spec_from_file_location(name, module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_migrated_course_serves_all_four_endpoints(
    store: CourseMapStore, client: TestClient, tmp_path: Path
) -> None:
    root = tmp_path / "course-source"
    root.mkdir()
    deck = root / "Lecture-01.pdf"
    deck.write_bytes(b"%PDF-1.4 demo")
    document = json.loads(json.dumps(COURSE))
    document["source_roots"] = [str(root)]
    document["lectures"][0]["slides"]["path"] = str(deck)
    document["lectures"][0]["readings"][0]["reading_material_id"] = "material_paper_1"
    write_map(store, document)
    legacy = {
        "course": client.get("/api/course-map").json(),
        "concepts": client.get("/api/course-map/concepts").json(),
        "lecture": client.get("/api/course-map/lectures/1").json(),
        "pdf": client.get("/api/course-map/lectures/1/pdf"),
    }
    assert legacy["pdf"].status_code == 200

    migrate = _migrate_module()
    report = migrate.migrate_course(store.directory)
    assert report["changed"] is True
    assert store.map_path.with_name("course_map.json.pre-split.bak").is_file()
    assert json.loads(store.map_path.read_text(encoding="utf-8"))["schema_version"] == 2

    overview_body = client.get("/api/course-map")
    assert overview_body.status_code == 200
    overview_body = overview_body.json()
    assert overview_body["course"]["name"] == "DEMO 101"
    assert overview_body["stats"] == legacy["course"]["stats"]
    first = overview_body["lectures"][0]
    assert first["mastery_topic_id"] == "topic_demo_1"
    assert first["practice_category_id"] == 7
    assert first["notebook_id"] == "nb_demo"
    assert first["title"] == "Course Overview"
    assert first["zh"] == "课程概览"

    graph_response = client.get("/api/course-map/concepts")
    assert graph_response.status_code == 200
    graph = graph_response.json()
    assert graph["stats"] == legacy["concepts"]["stats"]
    concept = concept_by_id(graph, "agent-loop")
    assert concept["definition"] == "观察→行动。"
    assert concept["vs"] == ["tool-use"]
    tool = concept_by_id(graph, "tool-use")
    assert tool["pre"] == ["agent-loop"]
    assert tool["definition"] == "调用外部能力。"
    assert concept["mastery_topic_id"] == "topic_demo_1"
    assert concept["reading_material_id"] == "material_demo_1"

    lecture_response = client.get("/api/course-map/lectures/1")
    assert lecture_response.status_code == 200
    lecture = lecture_response.json()["lecture"]
    assert lecture["slides"]["outline"][0]["title"] == "What Are Agents?"
    assert lecture["slides"]["reading_material_id"] == "material_demo_1"
    assert lecture["readings"][0]["label"] == "ReAct"
    assert lecture["readings"][0]["reading_material_id"] == "material_paper_1"
    assert lecture["mastery_topic_id"] == "topic_demo_1"
    assert lecture["practice_category_id"] == 7
    assert lecture["notebook_id"] == "nb_demo"
    assert lecture["concepts"][0]["definition"] == "观察→行动。"

    assert client.get("/api/course-map/lectures/1/pdf").status_code == 200


def test_legacy_course_map_content_wins_over_markdown_files(
    store: CourseMapStore, client: TestClient
) -> None:
    write_map(store)
    write_md(
        store,
        {
            "index.md": '---\ntitle: "手改课名"\n---\n\n# 手改课名\n',
            "lectures/01.md": "# L01 · 手改标题\n\n手改释义\n",
        },
    )

    body = client.get("/api/course-map").json()
    lecture = client.get("/api/course-map/lectures/1").json()["lecture"]

    # Before an explicit migration the document on disk is still the source.
    assert body["course"]["name"] == "DEMO 101"
    assert lecture["zh"] == "课程概览"
    assert lecture["concepts"][0]["definition"] == ""
    assert lecture["concepts"][0]["def"] == "观察→行动."
