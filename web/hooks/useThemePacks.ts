"use client";

import { useEffect, useSyncExternalStore } from "react";

import {
  getThemePacksSnapshot,
  loadThemePacks,
  subscribeThemePacks,
  type ThemePackMeta,
} from "@/lib/theme-packs";

const SERVER_SNAPSHOT: readonly never[] = [];

/**
 * External theme packs the backend discovered in the data directory.
 *
 * One shared store backs every consumer (runtime activation and the
 * Appearance cards), so opening the settings page and activating a pack share
 * a single `GET /api/ext/themes`.
 */
export function useThemePacks(): readonly ThemePackMeta[] {
  const packs = useSyncExternalStore(
    subscribeThemePacks,
    getThemePacksSnapshot,
    () => SERVER_SNAPSHOT,
  );
  useEffect(() => {
    void loadThemePacks();
  }, []);
  return packs;
}
