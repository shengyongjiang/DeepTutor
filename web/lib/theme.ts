/**
 * Theme persistence utilities.
 * An explicit palette is stored as itself. "system", and a missing value,
 * follow the OS and must not freeze the first detected palette into storage.
 *
 * Four palettes ship in app/globals.css and are selected by class. Everything
 * else is a runtime external theme pack: its id lives in the same storage key,
 * but the document is painted by a `<style id="dt-ext-theme-pack">` element
 * whose CSS the server generated and scoped to `html[data-theme="<id>"]`.
 * This module owns the synchronously-readable cache for that CSS so a reload
 * can paint the pack before React hydrates.
 */

import { browserStorage } from "@/shared/storage";

export const BUILT_IN_THEMES = ["light", "dark", "glass", "snow"] as const;
export type BuiltInTheme = (typeof BUILT_IN_THEMES)[number];

/** A built-in palette id or an external theme pack id. */
export type Theme = BuiltInTheme | (string & {});

/** Explicit palette, or "system" to follow prefers-color-scheme. */
export type ThemePreference = Theme | "system";

/** Compatibility alias: the five cards the Appearance page always offers. */
export type BuiltInThemePreference = "system" | BuiltInTheme;

export const THEME_STORAGE_KEY = "deeptutor-theme";
export const THEME_EVENT = "deeptutor:theme";

/** Element id of the injected external pack stylesheet. */
export const THEME_PACK_STYLE_ID = "dt-ext-theme-pack";
/** Cache entry holding a pack's rendered CSS (`{version, etag, css}`). */
export const THEME_PACK_CACHE_PREFIX = "deeptutor.theme-pack:";
/** Cache entry holding the pack's `based_on`/`mode` for the pre-JS paint. */
export const THEME_PACK_META_CACHE_PREFIX = "deeptutor.theme-pack-meta:";

const THEME_ID_PATTERN = /^[a-z0-9][a-z0-9-]{0,62}$/;
const RESERVED_THEME_IDS = new Set<string>(["light", "dark", "glass", "snow", "system"]);

const EXPLICIT_THEMES = new Set<string>(BUILT_IN_THEMES);

let themeEventAttached = false;

/** The subset of a pack's metadata the document needs to paint itself. */
export type ThemePackApplyMeta = {
  based_on: BuiltInTheme;
  mode: "light" | "dark" | "both";
  version?: string;
  etag?: string;
};

function attachThemeEventListener(): void {
  if (themeEventAttached || typeof window === "undefined") return;
  themeEventAttached = true;
  window.addEventListener(THEME_EVENT, (event: Event) => {
    const next = (event as CustomEvent<{ theme?: unknown }>).detail?.theme;
    // The desktop shell menu only offers the built-in palettes and "system".
    // External packs are chosen in the web UI, where their metadata is known.
    if (next === "system" || (typeof next === "string" && EXPLICIT_THEMES.has(next))) {
      setTheme(next as ThemePreference);
    }
  });
}

type ThemeChangeListener = (theme: Theme) => void;
const themeListeners = new Set<ThemeChangeListener>();

let systemMedia: MediaQueryList | null = null;
let systemMediaHandler: ((event: MediaQueryListEvent) => void) | null = null;

/** True for one of the four palettes that live in globals.css. */
export function isBuiltInTheme(value: unknown): value is BuiltInTheme {
  return typeof value === "string" && EXPLICIT_THEMES.has(value);
}

/** True for an id an external pack may own (shape + not reserved). */
export function isValidThemeId(value: unknown): value is string {
  return (
    typeof value === "string" &&
    THEME_ID_PATTERN.test(value) &&
    !RESERVED_THEME_IDS.has(value)
  );
}

function isExplicitTheme(value: string | null): value is Theme {
  return value !== null && (EXPLICIT_THEMES.has(value) || isValidThemeId(value));
}

function followsSystem(preference: ThemePreference | null): boolean {
  return preference === null || preference === "system";
}

function prefersDarkCanvas(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches
  );
}

/**
 * Subscribe to resolved theme changes (explicit choices and live OS updates).
 */
export function subscribeToThemeChanges(listener: ThemeChangeListener): () => void {
  themeListeners.add(listener);
  return () => themeListeners.delete(listener);
}

/**
 * Notify all listeners of a resolved theme change.
 */
function notifyThemeChange(theme: Theme): void {
  themeListeners.forEach((listener) => listener(theme));
}

function readStoredPreferenceRaw(): string | null {
  if (typeof window === "undefined") return null;

  try {
    return browserStorage.readRaw("local", THEME_STORAGE_KEY);
  } catch (e) {
    // Silently fail - localStorage may be disabled
    return null;
  }
}

function readCachedJson<T>(key: string): T | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = browserStorage.readRaw("local", key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as unknown;
    return parsed && typeof parsed === "object" ? (parsed as T) : null;
  } catch (e) {
    // Corrupt cache entries are treated as missing; they are refetched.
    return null;
  }
}

/** Cached `based_on`/`mode` for a pack, or null when never loaded here. */
export function readCachedThemePackMeta(themeId: string): ThemePackApplyMeta | null {
  if (!isValidThemeId(themeId)) return null;
  const raw = readCachedJson<Partial<ThemePackApplyMeta>>(
    `${THEME_PACK_META_CACHE_PREFIX}${themeId}`,
  );
  if (!raw) return null;
  if (raw.mode !== "light" && raw.mode !== "dark" && raw.mode !== "both") return null;
  if (!isBuiltInTheme(raw.based_on)) return null;
  return {
    based_on: raw.based_on,
    mode: raw.mode,
    version: typeof raw.version === "string" ? raw.version : undefined,
    etag: typeof raw.etag === "string" ? raw.etag : undefined,
  };
}

export function writeCachedThemePackMeta(themeId: string, meta: ThemePackApplyMeta): void {
  if (typeof window === "undefined" || !isValidThemeId(themeId)) return;
  try {
    browserStorage.writeRaw(
      "local",
      `${THEME_PACK_META_CACHE_PREFIX}${themeId}`,
      JSON.stringify(meta),
    );
  } catch (e) {
    // Cache is an optimisation for the first paint only.
  }
}

export type CachedThemePackCss = { css: string; version?: string; etag?: string };

/** Cached rendered CSS entry for a pack, or null when nothing is cached. */
export function readCachedThemePackEntry(themeId: string): CachedThemePackCss | null {
  if (!isValidThemeId(themeId)) return null;
  const cached = readCachedJson<CachedThemePackCss>(`${THEME_PACK_CACHE_PREFIX}${themeId}`);
  if (!cached || typeof cached.css !== "string") return null;
  return cached;
}

/** Cached rendered CSS for a pack, or null when absent/stale by etag. */
export function readCachedThemePackCss(themeId: string, etag?: string): string | null {
  const cached = readCachedThemePackEntry(themeId);
  if (!cached) return null;
  if (etag && cached.etag && cached.etag !== etag) return null;
  return cached.css;
}

export function writeCachedThemePackCss(
  themeId: string,
  css: string,
  meta: { version?: string; etag?: string },
): void {
  if (typeof window === "undefined" || !isValidThemeId(themeId)) return;
  try {
    browserStorage.writeRaw(
      "local",
      `${THEME_PACK_CACHE_PREFIX}${themeId}`,
      JSON.stringify({ css, version: meta.version, etag: meta.etag }),
    );
  } catch (e) {
    // Storage may be full; the already-injected style still paints this load.
  }
}

/**
 * Stored choice, including "system". Missing or unrecognized values are null,
 * which means "follow the OS" without writing anything.
 */
export function getStoredThemePreference(): ThemePreference | null {
  const stored = readStoredPreferenceRaw();
  if (stored === "system" || isExplicitTheme(stored)) return stored;
  return null;
}

/**
 * Explicit stored palette. "system" and a missing value return null so callers
 * can fall through to the live OS palette without treating it as a choice.
 */
export function getStoredTheme(): Theme | null {
  const preference = getStoredThemePreference();
  if (!preference || preference === "system") return null;
  return preference;
}

/**
 * Save a theme preference to localStorage.
 * Pass "system" to remember that the OS should keep winning.
 */
export function saveThemeToStorage(theme: ThemePreference): boolean {
  if (typeof window === "undefined") return false;

  try {
    return browserStorage.writeRaw("local", THEME_STORAGE_KEY, theme);
  } catch (e) {
    // Silently fail - localStorage may be disabled or full
    return false;
  }
}

/**
 * Get system preference for theme.
 * Light systems get "snow" (the pure-white Default theme); dark systems
 * get "dark". Must stay in sync with the inline ThemeScript fallback.
 */
export function getSystemTheme(): BuiltInTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "snow";
  }

  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "snow";
}

/** Resolve a preference to the palette that should be on the document. */
export function resolveTheme(preference: ThemePreference | null): Theme {
  if (preference && preference !== "system") return preference;
  return getSystemTheme();
}

/**
 * Which built-in classes paint an external pack while its CSS is loading.
 * `mode: "both"` follows the OS; otherwise the declared mode wins so a pack
 * never flashes the opposite palette on its first frame.
 */
function packPalette(meta: ThemePackApplyMeta): {
  dark: boolean;
  glass: boolean;
  snow: boolean;
} {
  const dark =
    meta.mode === "dark"
      ? true
      : meta.mode === "light"
        ? false
        : prefersDarkCanvas();
  return {
    dark,
    glass: meta.based_on === "glass",
    snow: meta.based_on === "snow",
  };
}

function builtInPalette(theme: Theme): {
  dark: boolean;
  glass: boolean;
  snow: boolean;
} {
  return {
    dark: theme === "dark" || theme === "glass",
    glass: theme === "glass",
    snow: theme === "snow",
  };
}

/** Whether a resolved theme paints on a dark canvas (charts, previews). */
export function themeUsesDarkCanvas(theme: Theme): boolean {
  if (isBuiltInTheme(theme)) return builtInPalette(theme).dark;
  const meta = readCachedThemePackMeta(theme);
  return meta ? packPalette(meta).dark : false;
}

/**
 * Apply a resolved palette to the document.
 *
 * `packMeta` is optional: a pack that was already cached on this browser
 * resolves it synchronously. Built-in themes drop any injected pack CSS so
 * switching back never leaves a stale stylesheet behind.
 */
export function applyThemeToDocument(theme: Theme, packMeta?: ThemePackApplyMeta | null): void {
  if (typeof document === "undefined") return;

  const html = document.documentElement;
  const meta = isBuiltInTheme(theme)
    ? null
    : (packMeta ?? readCachedThemePackMeta(theme));
  const palette = meta ? packPalette(meta) : builtInPalette(theme);

  html.dataset.theme = theme;
  html.classList.toggle("dark", palette.dark);
  html.classList.toggle("theme-glass", palette.glass);
  html.classList.toggle("theme-snow", palette.snow);

  if (!meta) {
    document.getElementById(THEME_PACK_STYLE_ID)?.remove();
  }
}

function detachSystemThemeListener(): void {
  if (systemMedia && systemMediaHandler) {
    systemMedia.removeEventListener("change", systemMediaHandler);
  }
  systemMedia = null;
  systemMediaHandler = null;
}

/**
 * Subscribe while the preference follows the OS. Explicit palettes detach.
 * Rebinding replaces any previous listener so a new matchMedia mock or a
 * preference change cannot stack handlers.
 */
function syncSystemThemeSubscription(preference: ThemePreference | null): void {
  detachSystemThemeListener();
  if (!followsSystem(preference)) return;
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return;
  }

  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const onChange = (event: MediaQueryListEvent) => {
    if (!followsSystem(getStoredThemePreference())) {
      detachSystemThemeListener();
      return;
    }
    const next: BuiltInTheme = event.matches ? "dark" : "snow";
    applyThemeToDocument(next);
    notifyThemeChange(next);
  };
  media.addEventListener("change", onChange);
  systemMedia = media;
  systemMediaHandler = onChange;
}

/**
 * Initialize theme on app startup.
 * Priority: explicit localStorage palette > live system preference.
 * A missing value follows the OS and is not written back.
 */
export function initializeTheme(): Theme {
  attachThemeEventListener();
  const preference = getStoredThemePreference();
  const resolved = resolveTheme(preference);
  applyThemeToDocument(resolved);
  syncSystemThemeSubscription(preference);
  return resolved;
}

/**
 * Set a preference and persist it.
 * "system" is stored as the choice itself; the document gets the live palette.
 */
export function setTheme(theme: ThemePreference): void {
  const resolved = resolveTheme(theme);
  applyThemeToDocument(resolved);
  saveThemeToStorage(theme);
  syncSystemThemeSubscription(theme);
  notifyThemeChange(resolved);
}
