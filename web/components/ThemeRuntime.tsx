"use client";

import { useEffect } from "react";

import {
  applyThemeToDocument,
  getStoredThemePreference,
  isBuiltInTheme,
  readCachedThemePackMeta,
  resolveTheme,
  subscribeToThemeChanges,
} from "@/lib/theme";
import { activateThemePack, loadThemePacks, paintCachedThemePack } from "@/lib/theme-packs";

/**
 * Keeps an external theme pack's stylesheet attached to the document.
 *
 * Built-in palettes are CSS classes owned by globals.css; a pack is a separate
 * `<style>` element the server generated. This component paints the cached CSS
 * immediately, refreshes it from `/api/ext/themes/<id>/tokens.css` (ETag-aware)
 * and drops it again when a built-in palette is selected. Mounted once from
 * the root layout; it never touches rendering, so the layout stays static.
 */
export default function ThemeRuntime() {
  useEffect(() => {
    let cancelled = false;
    let media: MediaQueryList | null = null;
    let mediaHandler: (() => void) | null = null;

    const detachMedia = () => {
      if (media && mediaHandler) media.removeEventListener("change", mediaHandler);
      media = null;
      mediaHandler = null;
    };

    const attachMedia = (theme: string) => {
      detachMedia();
      if (typeof window.matchMedia !== "function") return;
      const mode = readCachedThemePackMeta(theme)?.mode;
      if (mode !== "both") return;
      const query = window.matchMedia("(prefers-color-scheme: dark)");
      mediaHandler = () => {
        applyThemeToDocument(theme, readCachedThemePackMeta(theme));
      };
      query.addEventListener("change", mediaHandler);
      media = query;
    };

    const sync = (theme: string) => {
      if (isBuiltInTheme(theme)) {
        // applyThemeToDocument already removed the injected stylesheet.
        detachMedia();
        return;
      }
      paintCachedThemePack(theme);
      void activateThemePack(theme).then((meta) => {
        if (cancelled) return;
        applyThemeToDocument(theme, meta ?? readCachedThemePackMeta(theme));
        attachMedia(theme);
      });
    };

    void loadThemePacks();
    sync(resolveTheme(getStoredThemePreference()));
    const unsubscribe = subscribeToThemeChanges(sync);

    return () => {
      cancelled = true;
      unsubscribe();
      detachMedia();
    };
  }, []);

  return null;
}
