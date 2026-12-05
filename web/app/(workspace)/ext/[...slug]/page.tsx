import { notFound } from "next/navigation";

import { matchExtensionRoute } from "@/extensions/.generated/registry";

/**
 * The one route every page plugin opens through.
 *
 * Plugins declare their paths in `plugin.json`; the build turns those into
 * `EXTENSION_ROUTES`, and this route resolves the URL against them — static
 * paths first, then `[param]` segments — and lazy-loads the matched page. A
 * URL no plugin claims is a 404, so a path cannot be "almost" a plugin page.
 * Route params reach the page as `params` (`/ext/x/lectures/[n]` → `{ n }`).
 */
export default async function ExtensionPageRoute({
  params,
}: {
  params: Promise<{ slug: string[] }>;
}) {
  const { slug } = await params;
  const match = matchExtensionRoute(`/ext/${(slug ?? []).join("/")}`);
  if (!match) notFound();
  const { default: ExtensionPage } = await match.route.load();
  return <ExtensionPage params={match.params} />;
}
