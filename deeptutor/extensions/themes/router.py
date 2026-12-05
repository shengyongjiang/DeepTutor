"""Public, read-only HTTP surface for runtime external theme packs.

Mounted at ``/api/ext/themes`` with the same public policy as
``/api/settings/ui``: the login and register pages have no session yet, and
they must paint in the user's chosen pack instead of flashing the default.
Packs are read from the data directory on demand, so installing one is a
directory copy, not a rebuild.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

from deeptutor.extensions.themes.service import (
    ThemePackError,
    list_theme_packs,
    load_theme_pack,
)

router = APIRouter()


def _etag_matches(header: str | None, etag: str) -> bool:
    if not header:
        return False
    candidates = [part.strip() for part in header.split(",")]
    return "*" in candidates or etag in candidates or f"W/{etag}" in candidates


@router.get("")
async def list_themes() -> list[dict]:
    """Metadata for every valid pack; broken packs are logged and skipped."""

    return [pack.metadata() for pack in list_theme_packs()]


@router.get("/{theme_id}/tokens.css")
async def theme_tokens_css(theme_id: str, request: Request) -> Response:
    try:
        pack = load_theme_pack(theme_id)
    except ThemePackError:
        # An invalid id and an invalid pack are both "no such theme" to the
        # client; the service already logged which rule the pack broke.
        raise HTTPException(status_code=404, detail="Theme pack not found") from None
    if pack is None:
        raise HTTPException(status_code=404, detail="Theme pack not found")
    etag = f'"{pack.etag}"'
    headers = {"ETag": etag, "Cache-Control": "no-cache"}
    if _etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=pack.css, media_type="text/css", headers=headers)
