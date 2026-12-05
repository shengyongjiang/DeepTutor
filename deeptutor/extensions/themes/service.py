"""Discover, validate and render runtime external theme packs.

A pack lives in ``<data>/user/settings/themes/<theme-id>`` and is read on
every request (with an mtime cache), so dropping a directory in or removing
it takes effect without restarting the container. Nothing here trusts the
pack: values are limited to a token whitelist and the generated CSS is scoped
to the pack's own ``html[data-theme="<id>"]`` selector, so a pack cannot
re-skin the built-in palettes or escape its selector.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import logging
from pathlib import Path
import re
import threading
from typing import Any, Mapping

from deeptutor.services.path_service import get_path_service

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "deeptutor.theme/v1"
THEME_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
BUILT_IN_THEME_IDS = ("light", "dark", "snow", "glass")
RESERVED_THEME_IDS = frozenset({*BUILT_IN_THEME_IDS, "system"})
THEME_MODES = ("light", "dark", "both")
DEFAULT_TOKENS_FILE = "tokens.css"
CSS_URL_TEMPLATE = "/api/ext/themes/{theme_id}/tokens.css"

MAX_MANIFEST_BYTES = 64 * 1024
MAX_CSS_BYTES = 256 * 1024
MAX_TOKEN_COUNT = 200
MAX_VALUE_LENGTH = 512

# Semantic tokens published by app/globals.css, plus the layout tokens from
# features/ui-layout/*. A pack may only override these; anything else is a
# typo at best and an attempt to reach a selector it does not own at worst.
ALLOWED_CSS_VARIABLES = frozenset(
    {
        "--background",
        "--foreground",
        "--card",
        "--card-foreground",
        "--popover",
        "--popover-foreground",
        "--primary",
        "--primary-foreground",
        "--secondary",
        "--secondary-foreground",
        "--muted",
        "--muted-foreground",
        "--accent",
        "--accent-foreground",
        "--destructive",
        "--destructive-foreground",
        "--border",
        "--input",
        "--ring",
        "--overlay",
        "--success",
        "--success-foreground",
        "--success-surface",
        "--warning",
        "--warning-foreground",
        "--warning-surface",
        "--info",
        "--info-foreground",
        "--info-surface",
        "--surface-raised",
        "--shadow-raised",
        "--folder-default",
        "--folder-blue",
        "--folder-teal",
        "--folder-green",
        "--folder-amber",
        "--folder-orange",
        "--folder-rose",
        "--folder-violet",
        "--folder-slate",
        "--dt-ink",
        "--dt-ease",
        "--dt-page-title-font",
        "--dt-desktop-card-border",
        "--dt-desktop-card-shadow",
        "--dt-desktop-shell-bg",
        "--dt-roster-fade-l",
        "--dt-roster-fade-r",
        "--dt-roster-label",
        "--dt-tray-reveal",
        "--dt-tray-travel",
        "--dt-tray-tuck",
    }
)
ALLOWED_CSS_VARIABLE_PREFIXES = ("--dt-radius-", "--dt-shadow-", "--dt-nav-")

_FORBIDDEN_CSS = (
    "javascript:",
    "expression(",
    "vbscript:",
    "-moz-binding",
    "behavior:",
    "</style",
    "<script",
)
# url() may only carry inline data; a remote URL would phone home from every
# page load and is exactly what "../../../etc" style probes look like.
_URL_ALLOWED = re.compile(r"url\(\s*(['\"]?)data:", re.IGNORECASE)
_URL_ANY = re.compile(r"url\(", re.IGNORECASE)
_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_FLAT_BLOCKS = re.compile(r"(?:\s*[^{}]*\{[^{}]*\})*\s*")
_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
_DECLARATION = re.compile(r"\s*(--[A-Za-z0-9-]+)\s*:\s*([^;{}]*?)\s*(;|$)")
_STYLE_PROPERTY = re.compile(r"\s*([-A-Za-z][A-Za-z0-9-]*)\s*:\s*([^;{}]*?)\s*(;|$)")
_SAFE_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class ThemePackError(ValueError):
    """A pack failed validation; the caller decides between skip and 404."""


@dataclass(frozen=True)
class ThemePack:
    theme_id: str
    name: dict[str, str]
    version: str
    author: str
    mode: str
    based_on: str
    preview: dict[str, str]
    css: str
    etag: str

    def metadata(self) -> dict[str, Any]:
        return {
            "id": self.theme_id,
            "name": dict(self.name),
            "version": self.version,
            "author": self.author,
            "mode": self.mode,
            "based_on": self.based_on,
            "preview": dict(self.preview),
            "css_url": CSS_URL_TEMPLATE.format(theme_id=self.theme_id),
            "etag": self.etag,
        }


def themes_root() -> Path:
    """Directory scanned for packs: ``<data>/user/settings/themes``."""

    return get_path_service().get_settings_dir() / "themes"


def is_valid_theme_id(theme_id: Any) -> bool:
    return (
        isinstance(theme_id, str)
        and THEME_ID_PATTERN.fullmatch(theme_id) is not None
        and theme_id not in RESERVED_THEME_IDS
    )


def _require_theme_id(theme_id: Any) -> str:
    if isinstance(theme_id, str) and theme_id in RESERVED_THEME_IDS:
        raise ThemePackError(f"Theme id {theme_id!r} is reserved for a built-in theme")
    if not is_valid_theme_id(theme_id):
        raise ThemePackError(f"Invalid theme id: {theme_id!r}")
    return theme_id


def _theme_directory(theme_id: Any, root: Path | None = None) -> Path:
    """Resolve one pack directory and prove it stays inside the themes root."""

    theme_id = _require_theme_id(theme_id)
    root = (root or themes_root()).resolve()
    directory = (root / theme_id).resolve()
    if directory.parent != root or not directory.is_relative_to(root):
        raise ThemePackError(f"Theme id {theme_id!r} escapes the themes directory")
    return directory


def _read_text(path: Path, limit: int) -> str:
    if path.stat().st_size > limit:
        raise ThemePackError(f"{path.name} is larger than {limit} bytes")
    return path.read_text(encoding="utf-8")


def _string_field(row: Mapping[str, Any], key: str, *, limit: int = 120) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ThemePackError(f"theme.json field {key!r} must be a non-empty string")
    value = value.strip()
    if len(value) > limit:
        raise ThemePackError(f"theme.json field {key!r} is longer than {limit} characters")
    return value


def _safe_value(value: str, *, where: str) -> str:
    value = " ".join(str(value).split())
    if not value:
        raise ThemePackError(f"Empty CSS value for {where}")
    if len(value) > MAX_VALUE_LENGTH:
        raise ThemePackError(f"CSS value for {where} is longer than {MAX_VALUE_LENGTH} characters")
    if any(token in value.lower() for token in _FORBIDDEN_CSS):
        raise ThemePackError(f"Unsafe CSS value for {where}")
    if _URL_ANY.search(value) and not _URL_ALLOWED.search(value):
        raise ThemePackError(f"External url() is not allowed for {where}")
    return value


def _allowed_variable(name: str) -> bool:
    return name in ALLOWED_CSS_VARIABLES or name.startswith(ALLOWED_CSS_VARIABLE_PREFIXES)


def _declarations(body: str) -> dict[str, str]:
    """Parse ``--token: value;`` pairs, rejecting anything else in the block."""

    result: dict[str, str] = {}
    position = 0
    while position < len(body):
        if body[position:].strip() == "":
            break
        match = _DECLARATION.match(body, position)
        if match is None:
            raise ThemePackError(f"Unsupported declaration near {body[position:][:40]!r}")
        name = match.group(1)
        if not _allowed_variable(name):
            raise ThemePackError(f"Unknown theme variable: {name}")
        result[name] = _safe_value(match.group(2), where=name)
        position = match.end()
    return result


def _token_declarations(text: str) -> dict[str, str]:
    """Harvest token declarations from a CSS file, ignoring its selectors."""

    text = _COMMENT.sub(" ", text)
    if "@" in text:
        raise ThemePackError("tokens.css may not contain at-rules")
    if "{" not in text and "}" not in text:
        return _declarations(text)
    if _FLAT_BLOCKS.fullmatch(text) is None:
        raise ThemePackError("tokens.css must be a flat list of declarations")
    result: dict[str, str] = {}
    for match in _BLOCK.finditer(text):
        result.update(_declarations(match.group(2)))
    return result


def _style_declarations(body: str) -> str:
    """Keep the body of a custom rule but reject script-bearing properties."""

    result: list[str] = []
    position = 0
    while position < len(body):
        if body[position:].strip() == "":
            break
        match = _STYLE_PROPERTY.match(body, position)
        if match is None:
            raise ThemePackError(f"Unsupported custom CSS near {body[position:][:40]!r}")
        value = _safe_value(match.group(2), where=match.group(1))
        result.append(f"{match.group(1)}: {value}")
        position = match.end()
    return "; ".join(result)


def _custom_css(text: str, theme_id: str) -> str:
    """Validate extra CSS and force every selector under the pack's scope."""

    text = _COMMENT.sub(" ", text)
    if "@" in text:
        raise ThemePackError("custom_css may not contain at-rules")
    if _FLAT_BLOCKS.fullmatch(text) is None:
        raise ThemePackError("custom_css must be a flat list of rules")
    prefix = f'html[data-theme="{theme_id}"]'
    allowed_next = {"", " ", "\t", "\n", ".", ":", "[", ">", "+", "~", "*", "#"}
    rules: list[str] = []
    for match in _BLOCK.finditer(text):
        selectors = [part.strip() for part in match.group(1).split(",") if part.strip()]
        if not selectors:
            raise ThemePackError("custom_css rule without a selector")
        for selector in selectors:
            if not selector.startswith(prefix) or selector[len(prefix) :][:1] not in allowed_next:
                raise ThemePackError(
                    f"custom_css selector must start with {prefix}: {selector[:60]!r}"
                )
        rules.append(f"{', '.join(selectors)} {{ {_style_declarations(match.group(2))} }}")
    return "\n".join(rules)


def _scoped_rule(selector: str, declarations: Mapping[str, str], theme_id: str) -> str:
    lines = [f"  {name}: {value};" for name, value in declarations.items()]
    return f"{selector} {{\n" + "\n".join(lines) + "\n}"


def _pack_file(directory: Path, filename: Any, *, field: str) -> Path:
    if not isinstance(filename, str) or _SAFE_FILENAME.fullmatch(filename) is None:
        raise ThemePackError(f"theme.json field {field!r} must be a plain file name")
    path = (directory / filename).resolve()
    if path.parent != directory:
        raise ThemePackError(f"theme.json field {field!r} escapes the theme directory")
    if not path.is_file():
        raise ThemePackError(f"theme.json field {field!r} points at a missing file")
    return path


def _name_map(raw: Any) -> dict[str, str]:
    if not isinstance(raw, Mapping):
        raise ThemePackError("theme.json field 'name' must be an object")
    english = raw.get("en")
    if not isinstance(english, str) or not english.strip():
        raise ThemePackError("theme.json field 'name.en' must be a non-empty string")
    names = {"en": english.strip()[:80]}
    chinese = raw.get("zh")
    names["zh"] = (
        chinese.strip()[:80] if isinstance(chinese, str) and chinese.strip() else names["en"]
    )
    return names


def _preview_map(raw: Any) -> dict[str, str]:
    if not isinstance(raw, Mapping):
        raise ThemePackError("theme.json field 'preview' must be an object")
    preview: dict[str, str] = {}
    for key in ("background", "primary", "foreground"):
        value = raw.get(key)
        if not isinstance(value, str):
            raise ThemePackError(f"theme.json field 'preview.{key}' must be a string")
        preview[key] = _safe_value(value, where=f"preview.{key}")
    card = raw.get("card")
    if card is not None:
        if not isinstance(card, str):
            raise ThemePackError("theme.json field 'preview.card' must be a string")
        preview["card"] = _safe_value(card, where="preview.card")
    if len(preview) > 8:
        raise ThemePackError("theme.json field 'preview' has too many entries")
    return preview


def _token_map(raw: Any, *, field: str) -> dict[str, str]:
    if not isinstance(raw, Mapping):
        raise ThemePackError(f"theme.json field {field!r} must be an object")
    if len(raw) > MAX_TOKEN_COUNT:
        raise ThemePackError(f"theme.json field {field!r} declares too many tokens")
    result: dict[str, str] = {}
    for name, value in raw.items():
        if not isinstance(name, str) or not isinstance(value, str):
            raise ThemePackError(f"theme.json field {field!r} must map names to strings")
        if not _allowed_variable(name):
            raise ThemePackError(f"Unknown theme variable: {name}")
        result[name] = _safe_value(value, where=name)
    return result


def _render(directory: Path, row: Mapping[str, Any], theme_id: str) -> str:
    inline_tokens = row.get("tokens")
    tokens_file = row.get("tokens_file", DEFAULT_TOKENS_FILE)
    if inline_tokens is not None:
        # Inline declarations win: a pack may keep a tokens.css around for
        # humans to read without it overriding the manifest.
        declarations = _token_map(inline_tokens, field="tokens")
    else:
        declarations = _token_declarations(
            _read_text(_pack_file(directory, tokens_file, field="tokens_file"), MAX_CSS_BYTES)
        )
    if not declarations:
        raise ThemePackError("theme pack declares no CSS tokens")

    dark_declarations: dict[str, str] = {}
    if row.get("tokens_dark") is not None:
        if row.get("mode") != "both":
            raise ThemePackError("theme.json field 'tokens_dark' requires mode 'both'")
        dark_declarations = _token_map(row["tokens_dark"], field="tokens_dark")

    rules = [_scoped_rule(f'html[data-theme="{theme_id}"]', declarations, theme_id)]
    if dark_declarations:
        rules.append(
            _scoped_rule(f'html[data-theme="{theme_id}"].dark', dark_declarations, theme_id)
        )
    custom = row.get("custom_css")
    if custom is not None:
        custom_path = _pack_file(directory, custom, field="custom_css")
        rules.append(_custom_css(_read_text(custom_path, MAX_CSS_BYTES), theme_id))
    return f"/* DeepTutor external theme pack: {theme_id} */\n" + "\n".join(rules) + "\n"


def _signature(directory: Path) -> tuple[Any, ...]:
    return tuple(
        (path.name, path.stat().st_mtime_ns, path.stat().st_size)
        for path in sorted(directory.iterdir())
        if path.is_file() and path.suffix in {".json", ".css"}
    )


_CACHE: dict[Path, tuple[tuple[Any, ...], ThemePack]] = {}
_CACHE_LOCK = threading.Lock()


def _parse(directory: Path) -> ThemePack:
    theme_id = directory.name
    manifest = directory / "theme.json"
    if not manifest.is_file():
        raise ThemePackError("theme.json is missing")
    try:
        row = json.loads(_read_text(manifest, MAX_MANIFEST_BYTES))
    except json.JSONDecodeError as exc:
        raise ThemePackError(f"theme.json is not valid JSON: {exc}") from exc
    if not isinstance(row, Mapping):
        raise ThemePackError("theme.json must be an object")
    if row.get("schema_version") != SCHEMA_VERSION:
        raise ThemePackError(f"theme.json schema_version must be {SCHEMA_VERSION!r}")
    if row.get("id") != theme_id:
        raise ThemePackError("theme.json id must match the pack directory name")
    mode = _string_field(row, "mode", limit=16)
    if mode not in THEME_MODES:
        raise ThemePackError(f"theme.json mode must be one of {', '.join(THEME_MODES)}")
    based_on = _string_field(row, "based_on", limit=16)
    if based_on not in BUILT_IN_THEME_IDS:
        raise ThemePackError(f"theme.json based_on must be one of {', '.join(BUILT_IN_THEME_IDS)}")
    css = _render(directory, row, theme_id)
    return ThemePack(
        theme_id=theme_id,
        name=_name_map(row.get("name")),
        version=_string_field(row, "version", limit=40),
        author=_string_field(row, "author"),
        mode=mode,
        based_on=based_on,
        preview=_preview_map(row.get("preview")),
        css=css,
        etag=hashlib.sha256(css.encode("utf-8")).hexdigest(),
    )


def load_theme_pack(theme_id: Any, *, root: Path | None = None) -> ThemePack | None:
    """Load one pack; ``None`` when the directory does not exist."""

    directory = _theme_directory(theme_id, root)
    if not directory.is_dir():
        return None
    try:
        signature = _signature(directory)
    except OSError as exc:
        raise ThemePackError(f"Cannot read theme pack {directory.name}: {exc}") from exc
    with _CACHE_LOCK:
        cached = _CACHE.get(directory)
    if cached is not None and cached[0] == signature:
        return cached[1]
    pack = _parse(directory)
    with _CACHE_LOCK:
        _CACHE[directory] = (signature, pack)
    return pack


def list_theme_packs(*, root: Path | None = None) -> list[ThemePack]:
    """Every valid pack, skipping (and logging) the ones a user broke."""

    theme_root = (root or themes_root()).resolve()
    if not theme_root.is_dir():
        return []
    packs: list[ThemePack] = []
    for entry in sorted(theme_root.iterdir()):
        if not entry.is_dir():
            continue
        try:
            pack = load_theme_pack(entry.name, root=theme_root)
        except (ThemePackError, OSError, ValueError) as exc:
            logger.warning("Skipping theme pack %s: %s", entry, exc)
            continue
        if pack is not None:
            packs.append(pack)
    return packs


def clear_cache() -> None:
    """Forget rendered packs (tests and operators editing a pack in place)."""

    with _CACHE_LOCK:
        _CACHE.clear()
