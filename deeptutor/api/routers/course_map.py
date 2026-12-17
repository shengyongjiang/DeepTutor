"""Course Map API: the imported course of the active Space plus learner state.

This router reads the course, one lecture and the Markdown export, records
learner progress, and edits/locks the Markdown files. Everything a page shows
is derived from the two JSON files in the Space's ``courses/`` directory, so an
ordinary Space that never ran the importer answers ``{"configured": false}``
and the sidebar keeps the entry out of the way.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from deeptutor.services.course_map import (
    ConceptProgressUpdate,
    CourseLecture,
    CourseMap,
    CourseMapStore,
    LectureProgressUpdate,
    MarkdownError,
    MarkdownLockUpdate,
    MarkdownUpdate,
    PaperProgressUpdate,
    concept_graph,
    course_md_dir,
    get_course_map_store,
    lecture_payload,
    lecture_slides_file,
    md_document,
    md_listing,
    overview,
    set_markdown_lock,
    write_markdown_file,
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


@router.get("/md")
async def get_course_markdown(path: str | None = Query(default=None)) -> Any:
    """The course's Markdown export: a file list, or one file's text.

    ``scripts/course_md_export.py`` writes ``courses/md/``; the pages render it
    instead of hand-written JSX. Without ``path`` this lists every file (with
    ``locked``, ``mtime`` and ``size``) so the page can tell "not exported yet"
    from "lecture missing"; with it, the raw Markdown comes back as
    ``text/markdown`` and those three values ride along as ``X-Course-Map-*``
    headers so existing text consumers stay compatible. A Space with no export
    answers an empty list, never an error.
    """
    store = get_course_map_store()
    root = await asyncio.to_thread(course_md_dir, store)
    if not path:
        return {"files": await asyncio.to_thread(md_listing, root)}
    try:
        _resolved, text, meta = await asyncio.to_thread(md_document, root, path)
    except MarkdownError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
    return PlainTextResponse(
        text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "X-Course-Map-Locked": "true" if meta["locked"] else "false",
            "X-Course-Map-Mtime": f"{meta['mtime']:.6f}",
            "X-Course-Map-Size": str(meta["size"]),
        },
    )


@router.put("/md")
async def put_course_markdown(payload: MarkdownUpdate) -> dict[str, Any]:
    """Save one Markdown file atomically, keeping its previous text as ``.bak``."""
    store = get_course_map_store()
    root = await asyncio.to_thread(course_md_dir, store)
    try:
        return await asyncio.to_thread(
            write_markdown_file,
            root,
            payload.path,
            payload.content,
            base_mtime=payload.base_mtime,
        )
    except MarkdownError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


@router.post("/md/lock")
async def post_course_markdown_lock(payload: MarkdownLockUpdate) -> dict[str, Any]:
    """Lock or unlock one Markdown file so the exporter leaves it alone."""
    store = get_course_map_store()
    root = await asyncio.to_thread(course_md_dir, store)
    try:
        return await asyncio.to_thread(
            set_markdown_lock,
            root,
            payload.path,
            payload.locked,
            locked_by=payload.locked_by,
        )
    except MarkdownError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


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
