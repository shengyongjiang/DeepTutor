"use client";

import { useMemo } from "react";

import type { ExtensionGateState } from "./types";
import { useCourseMapAvailable } from "./course-map/availability";

/**
 * The gates a plugin manifest can name.
 *
 * A gate answers one question about the current workspace ("does this Space
 * have an imported course?"), and every route and nav entry that names it is
 * hidden together. Adding a gate is a host change: declare it here (and in
 * `scripts/sync-extensions.mjs`, which validates manifests against it), then
 * use its name in a `plugin.json`. A name the host does not resolve reads as
 * `false`, so a plugin that guesses wrong is hidden rather than shown broken.
 */

/** The same answers for the workspace this tab is in. */
export function useExtensionGates(): ExtensionGateState {
  const workspaceHasCourse = useCourseMapAvailable();
  return useMemo(
    () => ({ always: true, "workspace-has-course": workspaceHasCourse }),
    [workspaceHasCourse],
  );
}
