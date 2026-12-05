"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { scopedUrl } from "@/lib/workspace-scope";
import { useActiveWorkspaceId } from "@/hooks/useActiveWorkspaceId";

/**
 * Whether the Space this tab is in has an imported course map.
 *
 * The entry is per-Space, not per-account: a learner can have a course map in
 * one Space and an ordinary Space beside it, and the sidebar must not offer
 * "Course Map" for the second. One request per Space is cached; a focus
 * re-check picks up an import that happened while the tab was open.
 */
const cache = new Map<string, Promise<boolean>>();

function readAvailable(workspaceId: string): Promise<boolean> {
  const cached = cache.get(workspaceId);
  if (cached) return cached;
  const pending = apiFetch(scopedUrl("/api/course-map", workspaceId))
    .then(async (response) => {
      if (!response.ok) return false;
      const body = (await response.json()) as { configured?: unknown };
      return body?.configured === true;
    })
    .catch(() => false);
  cache.set(workspaceId, pending);
  return pending;
}

export function useCourseMapAvailable(): boolean {
  const workspaceId = useActiveWorkspaceId();
  // Keyed by Space so switching Spaces hides the entry until the next answer,
  // instead of offering the previous Space's course for a moment.
  const [resolved, setResolved] = useState<{ workspaceId: string; available: boolean } | null>(
    null,
  );

  useEffect(() => {
    let active = true;
    const run = () => {
      void readAvailable(workspaceId).then((available) => {
        if (active) setResolved({ workspaceId, available });
      });
    };
    run();
    // An import can land while the tab stays open; re-ask when it comes back.
    const recheck = () => {
      cache.delete(workspaceId);
      run();
    };
    window.addEventListener("focus", recheck);
    return () => {
      active = false;
      window.removeEventListener("focus", recheck);
    };
  }, [workspaceId]);

  return resolved?.workspaceId === workspaceId ? resolved.available : false;
}
