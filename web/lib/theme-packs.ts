/**
 * Runtime external theme packs: list discovery, CSS activation and the
 * localStorage cache that lets the next page load paint before hydration.
 *
 * The server renders and scopes a pack's CSS (`/api/ext/themes/<id>/tokens.css`),
 * so this module never assembles CSS: it fetches, caches and injects it into a
 * single `<style id="dt-ext-theme-pack">` element. One shared store backs both
 * the runtime that activates the pack and the Appearance cards that list it.
 */

import { apiFetch, apiUrl } from "@/lib/api";
import {
  applyThemeToDocument,
  BUILT_IN_THEMES,
  readCachedThemePackCss,
  readCachedThemePackEntry,
  readCachedThemePackMeta,
  THEME_PACK_STYLE_ID,
  type BuiltInTheme,
  writeCachedThemePackCss,
  writeCachedThemePackMeta,
} from "@/lib/theme";

export type ThemePackMode = "light" | "dark" | "both";

export type ThemePackMeta = {
  id: string;
  name: { en: string; zh: string };
  version: string;
  author: string;
  mode: ThemePackMode;
  based_on: BuiltInTheme;
  preview: {
    background: string;
    primary: string;
    foreground: string;
    card?: string;
  };
  css_url: string;
  etag: string;
};

const EMPTY_PACKS: readonly ThemePackMeta[] = Object.freeze([]);
const PACK_CSS_PATH = "/api/ext/themes/";

let packs: readonly ThemePackMeta[] = EMPTY_PACKS;
let inflight: Promise<readonly ThemePackMeta[]> | null = null;
const listeners = new Set<() => void>();

function notify(): void {
  listeners.forEach((listener) => listener());
}

export function subscribeThemePacks(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getThemePacksSnapshot(): readonly ThemePackMeta[] {
  return packs;
}

function readString(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

/** Drop anything the document could not safely paint. */
function normalizePack(raw: unknown): ThemePackMeta | null {
  if (!raw || typeof raw !== "object") return null;
  const row = raw as Record<string, unknown>;
  const id = readString(row.id);
  if (!id || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(id)) return null;
  if ((BUILT_IN_THEMES as readonly string[]).includes(id) || id === "system") return null;
  const mode = row.mode;
  if (mode !== "light" && mode !== "dark" && mode !== "both") return null;
  const basedOn = row.based_on;
  if (!(BUILT_IN_THEMES as readonly string[]).includes(basedOn as string)) return null;
  const name = (row.name ?? {}) as Record<string, unknown>;
  const preview = (row.preview ?? {}) as Record<string, unknown>;
  const background = readString(preview.background);
  const primary = readString(preview.primary);
  const foreground = readString(preview.foreground);
  if (!background || !primary || !foreground) return null;
  const card = readString(preview.card);
  const cssUrl = readString(row.css_url) ?? `${PACK_CSS_PATH}${id}/tokens.css`;
  return {
    id,
    name: {
      en: readString(name.en) ?? id,
      zh: readString(name.zh) ?? readString(name.en) ?? id,
    },
    version: readString(row.version) ?? "1.0.0",
    author: readString(row.author) ?? "",
    mode,
    based_on: basedOn as BuiltInTheme,
    preview: { background, primary, foreground, ...(card ? { card } : {}) },
    css_url: cssUrl.startsWith(PACK_CSS_PATH) ? cssUrl : `${PACK_CSS_PATH}${id}/tokens.css`,
    etag: readString(row.etag) ?? "",
  };
}

async function requestThemePacks(): Promise<readonly ThemePackMeta[]> {
  try {
    const response = await apiFetch(apiUrl("/api/ext/themes"), {
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return packs;
    const payload = (await response.json()) as unknown;
    const rows = Array.isArray(payload)
      ? payload
      : Array.isArray((payload as { themes?: unknown })?.themes)
        ? ((payload as { themes: unknown[] }).themes as unknown[])
        : [];
    packs = rows
      .map(normalizePack)
      .filter((pack): pack is ThemePackMeta => pack !== null)
      .sort((left, right) => left.id.localeCompare(right.id));
    notify();
    return packs;
  } catch (error) {
    // Keep whatever list is already known: a transient network failure must
    // not empty the settings section or drop the active pack.
    return packs;
  }
}

/**
 * Fetch the pack list once per page load. `force` refetches after a failed
 * activation (the directory may have been removed since the last fetch).
 */
export function loadThemePacks(options?: { force?: boolean }): Promise<readonly ThemePackMeta[]> {
  if (options?.force) inflight = null;
  if (!inflight) {
    inflight = requestThemePacks().finally(() => {
      inflight = null;
    });
  }
  return inflight;
}

function packStyleElement(): HTMLStyleElement {
  const existing = document.getElementById(THEME_PACK_STYLE_ID);
  if (existing instanceof HTMLStyleElement) return existing;
  const style = document.createElement("style");
  style.id = THEME_PACK_STYLE_ID;
  document.head.appendChild(style);
  return style;
}

function injectCss(css: string): void {
  if (typeof document === "undefined") return;
  const style = packStyleElement();
  if (style.textContent !== css) style.textContent = css;
}

/** Remove the injected pack stylesheet (built-in themes own their CSS). */
export function removeThemePackStyle(): void {
  if (typeof document === "undefined") return;
  document.getElementById(THEME_PACK_STYLE_ID)?.remove();
}

/** Paint a pack from cache synchronously; returns false when nothing is cached. */
export function paintCachedThemePack(themeId: string): boolean {
  const css = readCachedThemePackCss(themeId);
  if (!css) return false;
  injectCss(css);
  return true;
}

/** The cached ETag, but only when it still matches what the server lists. */
function reusableEtag(themeId: string, current: string): string | null {
  const cached = readCachedThemePackEntry(themeId);
  return cached?.etag && current && cached.etag === current ? cached.etag : null;
}

/**
 * Activate one pack end to end: paint the cache, refresh the CSS from the API
 * (honouring the cached ETag), re-cache it and return the metadata the
 * document needs for its fallback classes. Returns null when the pack is gone.
 */
export async function activateThemePack(themeId: string): Promise<ThemePackMeta | null> {
  const cachedMeta = readCachedThemePackMeta(themeId);
  if (cachedMeta) applyThemeToDocument(themeId, cachedMeta);
  paintCachedThemePack(themeId);

  const list = packs.length ? packs : await loadThemePacks({ force: !packs.length });
  const meta = list.find((pack) => pack.id === themeId) ?? null;
  if (!meta) {
    if (!cachedMeta) return null;
  }
  const resolved = meta ?? {
    id: themeId,
    name: { en: themeId, zh: themeId },
    version: cachedMeta?.version ?? "",
    author: "",
    mode: cachedMeta?.mode ?? "light",
    based_on: cachedMeta?.based_on ?? "light",
    preview: { background: "", primary: "", foreground: "" },
    css_url: `${PACK_CSS_PATH}${themeId}/tokens.css`,
    etag: cachedMeta?.etag ?? "",
  };
  writeCachedThemePackMeta(themeId, {
    based_on: resolved.based_on,
    mode: resolved.mode,
    version: resolved.version,
    etag: resolved.etag,
  });

  const etag = reusableEtag(themeId, resolved.etag);
  try {
    const response = await apiFetch(apiUrl(resolved.css_url), {
      headers: etag ? { "If-None-Match": `"${etag}"` } : undefined,
    });
    if (response.status === 304) {
      paintCachedThemePack(themeId);
      return meta;
    }
    if (response.status === 404) {
      // The pack was removed from the data directory: drop its stylesheet so
      // the document falls back to the built-in palette it was based on.
      removeThemePackStyle();
      return null;
    }
    if (!response.ok) return meta;
    const css = await response.text();
    // Defensive: a stylesheet that is not scoped to this pack would leak over
    // the built-in palettes, so it is not injected even if the server sent it.
    if (!css.includes(`html[data-theme="${themeId}"]`)) return meta;
    injectCss(css);
    writeCachedThemePackCss(themeId, css, { version: resolved.version, etag: resolved.etag });
    return meta;
  } catch (error) {
    return meta;
  }
}
