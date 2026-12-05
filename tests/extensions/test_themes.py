"""Runtime external theme packs: discovery, CSS safety, API and isolation."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from deeptutor.extensions.themes import service

TOKENS_TEXT = """
/* warm paper */
--background: #fdf8f0;
--foreground: #221a12;
--primary: #1f4b7a;
--primary-foreground: #ffffff;
"""


def pack_manifest(theme_id: str, **overrides) -> dict:
    row = {
        "schema_version": "deeptutor.theme/v1",
        "id": theme_id,
        "name": {"en": "Academic Paper", "zh": "学术纸感"},
        "version": "1.0.0",
        "author": "DeepTutor",
        "mode": "light",
        "based_on": "light",
        "preview": {
            "background": "#fdf8f0",
            "primary": "#1f4b7a",
            "foreground": "#221a12",
        },
        "tokens_file": "tokens.css",
    }
    row.update(overrides)
    return row


def write_pack(
    root: Path,
    theme_id: str = "academic-paper",
    *,
    tokens: str = TOKENS_TEXT,
    manifest: dict | None = None,
    extra_css: str | None = None,
) -> Path:
    directory = root / theme_id
    directory.mkdir(parents=True, exist_ok=True)
    row = manifest if manifest is not None else pack_manifest(theme_id)
    (directory / "theme.json").write_text(json.dumps(row), encoding="utf-8")
    if tokens:
        (directory / "tokens.css").write_text(tokens, encoding="utf-8")
    if extra_css is not None:
        (directory / "extra.css").write_text(extra_css, encoding="utf-8")
    return directory


@pytest.fixture
def themes_root(tmp_path, monkeypatch):
    root = tmp_path / "settings/themes"
    root.mkdir(parents=True)
    monkeypatch.setattr(service, "themes_root", lambda: root)
    service.clear_cache()
    yield root
    service.clear_cache()


def test_pack_css_is_scoped_to_the_pack_selector(themes_root):
    write_pack(themes_root)

    pack = service.load_theme_pack("academic-paper")

    assert pack is not None
    assert 'html[data-theme="academic-paper"] {' in pack.css
    assert "--background: #fdf8f0;" in pack.css
    assert ":root" not in pack.css
    assert pack.metadata()["css_url"] == "/api/ext/themes/academic-paper/tokens.css"
    assert pack.metadata()["name"] == {"en": "Academic Paper", "zh": "学术纸感"}


def test_inline_tokens_and_dark_variant(themes_root):
    write_pack(
        themes_root,
        "forest-night",
        tokens="",
        manifest=pack_manifest(
            "forest-night",
            mode="both",
            based_on="dark",
            tokens={"--background": "#0f1b16", "--primary": "#3ddc97"},
            tokens_dark={"--background": "#08120e"},
        ),
    )

    pack = service.load_theme_pack("forest-night")

    assert pack is not None
    assert 'html[data-theme="forest-night"] {' in pack.css
    assert 'html[data-theme="forest-night"].dark {' in pack.css
    assert "--primary: #3ddc97;" in pack.css


@pytest.mark.parametrize(
    "overrides",
    [
        {"schema_version": "deeptutor.theme/v2"},
        {"id": "other-id"},
        {"mode": "sepia"},
        {"based_on": "neon"},
        {"name": {}},
        {"preview": {"background": "#fff"}},
        {"version": ""},
    ],
)
def test_invalid_manifests_are_rejected(themes_root, overrides):
    theme_id = "academic-paper"
    row = pack_manifest(theme_id, **overrides)
    row["id"] = overrides.get("id", theme_id)
    write_pack(themes_root, theme_id, manifest=row)

    with pytest.raises(service.ThemePackError):
        service.load_theme_pack(theme_id)


@pytest.mark.parametrize(
    "tokens",
    [
        "--unknown-token: #fff;\n",
        "--background: url(https://example.com/bg.png);\n",
        "--background: javascript:alert(1);\n",
        "--background: expression(alert(1));\n",
        "@import url('https://example.com/x.css');\n--background: #fff;\n",
        "--primary: var(--background); color: red;\n",
        "--background: #fff;\n--foreground: #000;\n@font-face { font-family: x; }\n",
    ],
)
def test_token_css_safety_whitelist(themes_root, tokens):
    write_pack(themes_root, tokens=tokens)

    with pytest.raises(service.ThemePackError):
        service.load_theme_pack("academic-paper")


def test_inline_tokens_are_checked_too(themes_root):
    write_pack(
        themes_root,
        tokens="",
        manifest=pack_manifest("academic-paper", tokens={"--made-up": "#fff"}),
    )

    with pytest.raises(service.ThemePackError, match="Unknown theme variable"):
        service.load_theme_pack("academic-paper")


def test_custom_css_must_stay_inside_the_pack_scope(themes_root):
    good = 'html[data-theme="academic-paper"] .surface-card { box-shadow: none; }\n'
    write_pack(
        themes_root,
        manifest=pack_manifest("academic-paper", custom_css="extra.css"),
        extra_css=good,
    )

    pack = service.load_theme_pack("academic-paper")

    assert pack is not None
    assert 'html[data-theme="academic-paper"] .surface-card {' in pack.css

    for css in (
        ".surface-card { box-shadow: none; }",
        'html[data-theme="other"] .surface-card { box-shadow: none; }',
        'html[data-theme="academic-paper"] .a { background: url(https://x.test/a.png); }',
        "@import url('https://x.test/a.css');",
        'html[data-theme="academic-paper"] .a { content: "</style>"; }',
    ):
        write_pack(
            themes_root,
            manifest=pack_manifest("academic-paper", custom_css="extra.css"),
            extra_css=css,
        )
        service.clear_cache()
        with pytest.raises(service.ThemePackError):
            service.load_theme_pack("academic-paper")


@pytest.mark.parametrize(
    "theme_id",
    ["../escape", "academic/paper", "Academic", "a" * 64, ""],
)
def test_theme_ids_are_validated(themes_root, theme_id):
    with pytest.raises(service.ThemePackError):
        service.load_theme_pack(theme_id)


@pytest.mark.parametrize("theme_id", ["light", "dark", "snow", "glass", "system"])
def test_builtin_theme_ids_are_reserved(themes_root, theme_id):
    with pytest.raises(service.ThemePackError, match="reserved"):
        service.load_theme_pack(theme_id)


def test_pack_directory_cannot_symlink_outside_the_root(themes_root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "theme.json").write_text(json.dumps(pack_manifest("escaped")), encoding="utf-8")
    (outside / "tokens.css").write_text(TOKENS_TEXT, encoding="utf-8")
    (themes_root / "escaped").symlink_to(outside, target_is_directory=True)

    with pytest.raises(service.ThemePackError):
        service.load_theme_pack("escaped")


def test_one_broken_pack_does_not_hide_the_others(themes_root, caplog):
    write_pack(themes_root, "academic-paper")
    write_pack(themes_root, "broken", tokens="--background: url(http://x.test/a.png);\n")
    write_pack(themes_root, "not-a-pack", tokens="")
    (themes_root / "not-a-pack/theme.json").unlink()

    ids = [pack.theme_id for pack in service.list_theme_packs()]

    assert ids == ["academic-paper"]
    assert "Skipping theme pack" in caplog.text


def test_edit_in_place_is_picked_up_without_a_restart(themes_root):
    write_pack(themes_root)
    first = service.load_theme_pack("academic-paper")
    assert first is not None

    (themes_root / "academic-paper/tokens.css").write_text(
        "--background: #101010;\n", encoding="utf-8"
    )
    second = service.load_theme_pack("academic-paper")

    assert second is not None
    assert second.etag != first.etag
    assert "--background: #101010;" in second.css


def test_api_lists_packs_and_serves_css_with_etag(themes_root):
    from deeptutor.extensions.themes.router import router

    write_pack(themes_root)
    app = FastAPI()
    app.include_router(router, prefix="/api/ext/themes")
    client = TestClient(app)

    listing = client.get("/api/ext/themes")
    assert listing.status_code == 200
    rows = listing.json()
    assert [row["id"] for row in rows] == ["academic-paper"]
    assert rows[0]["mode"] == "light"
    assert rows[0]["based_on"] == "light"
    assert rows[0]["preview"]["primary"] == "#1f4b7a"

    css = client.get("/api/ext/themes/academic-paper/tokens.css")
    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert css.headers["cache-control"] == "no-cache"
    etag = css.headers["etag"]
    assert 'html[data-theme="academic-paper"] {' in css.text

    not_modified = client.get(
        "/api/ext/themes/academic-paper/tokens.css",
        headers={"If-None-Match": etag},
    )
    assert not_modified.status_code == 304
    assert not_modified.headers["etag"] == etag

    missing = client.get("/api/ext/themes/does-not-exist/tokens.css")
    assert missing.status_code == 404
    traversal = client.get("/api/ext/themes/..%2Fescape/tokens.css")
    assert traversal.status_code == 404


def test_settings_router_accepts_external_theme_ids():
    from deeptutor.api.routers import settings as settings_router

    assert settings_router.UISettingsUpdate(theme="academic-paper").theme == "academic-paper"
    assert settings_router.ThemeUpdate(theme="forest-night").theme == "forest-night"
    with pytest.raises(ValueError):
        settings_router.UISettingsUpdate(theme="Not A Theme")
    with pytest.raises(ValueError):
        settings_router.ThemeUpdate(theme="a/../b")


@pytest.mark.parametrize("theme_id", ["academic-paper", "forest-night"])
def test_shipped_example_packs_validate(theme_id):
    examples = Path(service.__file__).with_name("examples")

    pack = service.load_theme_pack(theme_id, root=examples)

    assert pack is not None
    assert pack.metadata()["css_url"] == f"/api/ext/themes/{theme_id}/tokens.css"
    assert pack.mode in {"light", "dark"}
    assert "--primary" in pack.css
    # iOS Safari repaints a fixed background on every scroll step, which reads
    # as a stutter over the reading canvas; a plain gradient avoids it.
    assert "background-attachment" not in pack.css
