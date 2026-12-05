"""Discovery of extension and runtime-overlay module manifests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deeptutor.modules import catalog


def manifest_row(module_id: str, *, distribution: str | None = None) -> dict:
    return {
        "schema_version": 1,
        "id": module_id,
        "distribution": distribution or f"deeptutor-{module_id}",
        "requires": [],
        "optional": [],
        "paths": [],
        "capabilities": {},
        "loops": {},
        "tools": {},
        "routes": [],
        "commands": [],
        "navigation": [],
        "services": [],
        "requirements": [],
        "executables": [],
    }


def write_manifest(directory: Path, row: dict) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{row['id']}.json"
    path.write_text(json.dumps(row), encoding="utf-8")
    return path


@pytest.fixture
def isolated_catalog(tmp_path, monkeypatch):
    """Point every discovery root at a throwaway checkout."""

    package_root = tmp_path / "deeptutor"
    (package_root / "modules").mkdir(parents=True)
    monkeypatch.setattr(catalog, "__file__", str(package_root / "modules" / "catalog.py"))
    monkeypatch.setattr(catalog, "state_path", lambda: tmp_path / "data/system/modules.json")
    catalog.manifests.cache_clear()
    yield package_root
    catalog.manifests.cache_clear()


def test_manifests_scan_builtin_extension_and_runtime_overlay(isolated_catalog, tmp_path):
    write_manifest(isolated_catalog / "modules/manifests", manifest_row("core"))
    write_manifest(isolated_catalog / "extensions/manifests", manifest_row("ext-alpha"))
    write_manifest(tmp_path / "data/system/modules.d", manifest_row("ext-beta"))

    rows = catalog.manifests()

    assert {"core", "ext-alpha", "ext-beta"} <= set(rows)
    assert rows["ext-beta"]["id"] == "ext-beta"


def test_runtime_overlay_with_bad_json_is_skipped_and_logged(isolated_catalog, tmp_path, caplog):
    write_manifest(isolated_catalog / "modules/manifests", manifest_row("core"))
    overlay = tmp_path / "data/system/modules.d"
    overlay.mkdir(parents=True)
    (overlay / "broken.json").write_text("{not json", encoding="utf-8")
    write_manifest(overlay, manifest_row("ext-beta"))

    rows = catalog.manifests()

    assert set(rows) == {"core", "ext-beta"}
    assert "Skipping module manifest" in caplog.text


def test_runtime_overlay_cannot_shadow_a_builtin_module(isolated_catalog, tmp_path, caplog):
    write_manifest(
        isolated_catalog / "modules/manifests",
        manifest_row("core", distribution="deeptutor"),
    )
    write_manifest(
        tmp_path / "data/system/modules.d",
        manifest_row("core", distribution="someone-elses-core"),
    )

    rows = catalog.manifests()

    assert rows["core"]["distribution"] == "deeptutor"
    assert "Duplicate module manifest id" in caplog.text


def test_in_repo_extension_manifest_must_be_valid(isolated_catalog):
    write_manifest(isolated_catalog / "modules/manifests", manifest_row("core"))
    bad = manifest_row("ext-broken")
    del bad["routes"]
    write_manifest(isolated_catalog / "extensions/manifests", bad)

    with pytest.raises(ValueError, match="Invalid module manifest"):
        catalog.manifests()


def test_checkout_ships_the_ext_themes_extension():
    """The repository manifest is what wires the theme API into the app."""

    catalog.manifests.cache_clear()
    try:
        row = catalog.manifests()["ext-themes"]
    finally:
        catalog.manifests.cache_clear()

    assert row["distribution"] == "deeptutor"
    assert [route["reference"] for route in row["routes"]] == [
        "deeptutor.extensions.themes.router:router"
    ]
    assert row["routes"][0]["auth"] == "public"
    assert row["routes"][0]["options"]["prefix"] == "/api/ext/themes"
