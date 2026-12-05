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
    CourseMap,
    CourseMapStore,
    CourseProgress,
    LectureProgressUpdate,
    PaperProgressUpdate,
    course_map_dir,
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
