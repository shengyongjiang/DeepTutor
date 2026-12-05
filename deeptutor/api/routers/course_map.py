"""Course Map API: the imported course of the active Space plus learner state.

Three things live here and nothing else: read the course, read one lecture, and
record progress. Everything a page shows is derived from the two JSON files in
the Space's ``courses/`` directory, so an ordinary Space that never ran the
importer answers ``{"configured": false}`` and the sidebar keeps the entry out
of the way.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from deeptutor.services.course_map import (
    ConceptProgressUpdate,
    CourseLecture,
    CourseMap,
    CourseMapStore,
    LectureProgressUpdate,
    PaperProgressUpdate,
    concept_graph,
    get_course_map_store,
    lecture_payload,
    lecture_slides_file,
    overview,
)

logger = logging.getLogger(__name__)

router = APIRouter()

UNCONFIGURED: dict[str, Any] = {"configured": False}


def _load(store: CourseMapStore) -> CourseMap | None:
    return store.course_map()


def _require_course(store: CourseMapStore) -> CourseMap:
    course = _load(store)
    if course is None:
        raise HTTPException(status_code=404, detail="This workspace has no course map.")
    return course


def _require_lecture(course: CourseMap, number: int) -> CourseLecture:
    for lecture in course.lectures:
        if lecture.n == number:
            return lecture
    raise HTTPException(status_code=404, detail=f"Lecture {number} is not in this course map.")


@router.get("")
async def get_course_map() -> dict[str, Any]:
    """Course overview, or ``configured: false`` when this Space has none."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_load, store)
    if course is None:
        return dict(UNCONFIGURED)
    progress = await asyncio.to_thread(store.progress)
    return overview(course, progress)


@router.get("/concepts")
async def get_concept_graph() -> dict[str, Any]:
    """The concept graph page: bands, nodes, edges and mastery KPIs."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_load, store)
    if course is None:
        return dict(UNCONFIGURED)
    progress = await asyncio.to_thread(store.progress)
    return await asyncio.to_thread(concept_graph, course, progress)


@router.patch("/concepts/{concept_id}/progress")
async def patch_concept_progress(concept_id: str, payload: ConceptProgressUpdate) -> dict[str, Any]:
    """Set one concept's mastery level (0-3) and return it with the new KPIs."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_require_course, store)
    progress = await asyncio.to_thread(store.progress)
    graph = await asyncio.to_thread(concept_graph, course, progress)
    if not any(row["id"] == concept_id for row in graph["concepts"]):
        raise HTTPException(
            status_code=404, detail=f"Concept {concept_id} is not in this course map."
        )
    saved = await asyncio.to_thread(store.update_concept, concept_id, payload)
    progress = await asyncio.to_thread(store.progress)
    updated = await asyncio.to_thread(concept_graph, course, progress)
    concept = next(row for row in updated["concepts"] if row["id"] == concept_id)
    return {"concept": concept, "progress": saved.model_dump(), "stats": updated["stats"]}


@router.get("/lectures/{lecture_number}")
async def get_lecture(lecture_number: int) -> dict[str, Any]:
    """One lecture's full hub: outline, readings, concepts and current state."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_require_course, store)
    lecture = _require_lecture(course, lecture_number)
    progress = await asyncio.to_thread(store.progress)
    return lecture_payload(course, progress, lecture)


@router.patch("/lectures/{lecture_number}/progress")
async def patch_lecture_progress(
    lecture_number: int, payload: LectureProgressUpdate
) -> dict[str, Any]:
    """Merge the learner's status/flags for one lecture and return the result."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_require_course, store)
    _require_lecture(course, lecture_number)
    if payload.model_dump(exclude_none=True) == {}:
        raise HTTPException(status_code=422, detail="No progress fields were given.")
    saved = await asyncio.to_thread(store.update_lecture, lecture_number, payload)
    return {"lecture": lecture_number, "progress": saved.model_dump()}


@router.patch("/papers/{paper_id}/progress")
async def patch_paper_progress(paper_id: str, payload: PaperProgressUpdate) -> dict[str, Any]:
    """Merge a paper's status and 0-5 star rating, keyed by the importer's id."""
    store = get_course_map_store()
    course = await asyncio.to_thread(_require_course, store)
    if not any(row.id == paper_id for lecture in course.lectures for row in lecture.readings):
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} is not in this course map.")
    if payload.model_dump(exclude_none=True) == {}:
        raise HTTPException(status_code=422, detail="No progress fields were given.")
    saved = await asyncio.to_thread(store.update_paper, paper_id, payload)
    return {"paper_id": paper_id, "progress": saved.model_dump()}


@router.get("/lectures/{lecture_number}/pdf")
async def get_lecture_slides_pdf(lecture_number: int) -> FileResponse:
    """The source slide PDF for one lecture, for a raw ``#page=N`` view.

    Immersive Reading is the primary reader; this answers the secondary
    "original PDF" action for a deck that is not in Reading yet. It only works
    where the imported course files are reachable from the server, so the UI
    falls back to the external slide URL when this 404s.
    """
    store = get_course_map_store()
    course = await asyncio.to_thread(_require_course, store)
    lecture = _require_lecture(course, lecture_number)
    path = await asyncio.to_thread(lecture_slides_file, course, lecture)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail="This lecture's slide PDF is not reachable from the server.",
        )
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
        content_disposition_type="inline",
    )


__all__ = ["router"]
