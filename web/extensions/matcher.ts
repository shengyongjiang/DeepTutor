import type { ExtensionRoute, ExtensionRouteMatch } from "./types";

/**
 * Route matching for declared extension pages.
 *
 * The host has one catch-all route (`app/(workspace)/ext/[...slug]`), so this
 * is the only place that decides which plugin page a URL opens. A declared
 * path is a list of segments in which `[name]` stands for one value: static
 * paths win over dynamic ones, and among dynamic paths the most specific wins
 * (most literal segments), so a page can never be shadowed by a looser route
 * declared later.
 */

const PARAM_SEGMENT = /^\[([^/\]]+)\]$/;

function isParam(segment: string): boolean {
  return PARAM_SEGMENT.test(segment);
}

/** The pathname without query, hash or a trailing slash. */
export function normalizeExtensionPath(pathname: string): string {
  const path = pathname.split("?")[0].split("#")[0];
  if (path.length > 1 && path.endsWith("/")) return path.slice(0, -1);
  return path === "" ? "/" : path;
}

function splitSegments(pathname: string): string[] {
  return normalizeExtensionPath(pathname).split("/").filter(Boolean);
}

function matchSegments(
  declared: readonly string[],
  actual: readonly string[],
): Record<string, string> | null {
  if (declared.length !== actual.length) return null;
  const params: Record<string, string> = {};
  for (let index = 0; index < declared.length; index += 1) {
    const segment = declared[index];
    const value = actual[index];
    const param = PARAM_SEGMENT.exec(segment);
    if (param) {
      params[param[1]] = value;
      continue;
    }
    if (segment !== value) return null;
  }
  return params;
}

function literalSegments(route: ExtensionRoute): number {
  return route.segments.filter((segment) => !isParam(segment)).length;
}

export function matchExtensionRoutes(
  routes: readonly ExtensionRoute[],
  pathname: string,
): ExtensionRouteMatch | null {
  const target = normalizeExtensionPath(pathname);
  const exact = routes.find(
    (route) => !route.segments.some(isParam) && route.path === target,
  );
  if (exact) return { route: exact, params: {} };

  const actual = splitSegments(target);
  const candidates: ExtensionRouteMatch[] = [];
  for (const route of routes) {
    if (!route.segments.some(isParam)) continue;
    const params = matchSegments(route.segments, actual);
    if (params) candidates.push({ route, params });
  }
  candidates.sort((left, right) => literalSegments(right.route) - literalSegments(left.route));
  return candidates[0] ?? null;
}
