"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslation } from "react-i18next";
import { AlertCircle, ArrowLeft, List, Network, RefreshCw, Search, X } from "lucide-react";
import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import { PageBarSlot } from "@/components/layout/PageChrome";
import { scopedUrl } from "@/lib/workspace-scope";
import {
  fetchConceptGraph,
  patchConceptProgress,
  type ConceptGraphOverview,
  type ConceptLevel,
  type ConceptNode,
} from "@/extensions/course-map/api";
import { ConceptDetail } from "./ConceptDetail";
import { ConceptGraphCanvas } from "./ConceptGraphCanvas";
import { courseMapCopy, fill, type CourseMapCopy } from "./copy";
import {
  EMPTY_FILTERS,
  adjacency,
  clusterColor,
  countsByLevel,
  dependentsOf,
  filterConcepts,
  layoutConceptGraph,
  visibleEdges,
  withConceptLevel,
  type ConceptFilters,
} from "./concept-graph-layout";
import { conceptContrastPrompt, conceptExplainPrompt, openChatWithPrompt } from "./concept-prompts";
import { CourseSurfaceTabs } from "./CourseSurfaceTabs";

type ViewMode = "graph" | "list";

/**
 * The concept graph page: the course's ideas as one readable map, plus the
 * four things a learner actually does with it — narrow to what is weak, read a
 * concept, mark how well they know it, and hand the hard comparisons to AI.
 *
 * The whole page is a pure function of two backend payloads (the graph and the
 * learner's levels); filter and selection state live in the URL so a link from
 * a lecture hub can land on one concept.
 */
export function ConceptGraphPage() {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const zh = (i18n.language ?? "").startsWith("zh");
  const router = useRouter();
  const pathname = usePathname() ?? "/ext/course-map/concepts";
  const searchParams = useSearchParams();

  const [graph, setGraph] = useState<ConceptGraphOverview | null>(null);
  const [unconfigured, setUnconfigured] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  const [filters, setFilters] = useState<ConceptFilters>(EMPTY_FILTERS);
  const [view, setView] = useState<ViewMode>("graph");
  const [selectedId, setSelectedId] = useState(searchParams.get("focus") ?? "");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    void fetchConceptGraph()
      .then(body => {
        if (!active) return;
        if (body.configured) {
          setGraph(body);
          setUnconfigured(false);
        } else {
          setGraph(null);
          setUnconfigured(true);
        }
        setError("");
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setError(caught instanceof Error ? caught.message : copy.loadFailed);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // `copy.loadFailed` is a fallback string, not a dependency.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revision]);

  // A link from a lecture hub names the concept it wants (`?focus=<id>`).
  useEffect(() => {
    const focus = searchParams.get("focus") ?? "";
    if (focus) setSelectedId(focus);
  }, [searchParams]);

  const retry = useCallback(() => setRevision(value => value + 1), []);

  const conceptsById = useMemo(() => {
    const out: Record<string, ConceptNode> = {};
    for (const concept of graph?.concepts ?? []) out[concept.id] = concept;
    return out;
  }, [graph]);

  // One colour per cluster, resolved from the whole course rather than the
  // filtered view, so filtering never repaints a band.
  const colours = useMemo(() => {
    const out: Record<string, string> = {};
    const place = (id: string, declared: Parameters<typeof clusterColor>[0]) => {
      if (id in out) return;
      out[id] = clusterColor(declared, Object.keys(out).length);
    };
    for (const cluster of graph?.clusters ?? []) place(cluster.id, cluster);
    for (const concept of graph?.concepts ?? []) {
      if (concept.cluster) place(concept.cluster, undefined);
    }
    return out;
  }, [graph]);

  const visible = useMemo(
    () => (graph ? filterConcepts(graph.concepts, filters) : []),
    [filters, graph],
  );
  const drawnEdges = useMemo(
    () => (graph ? visibleEdges(graph.edges, visible) : []),
    [graph, visible],
  );
  const layout = useMemo(
    () => layoutConceptGraph(visible, graph?.clusters ?? [], drawnEdges, colours),
    [colours, drawnEdges, graph, visible],
  );
  const neighbours = useMemo(() => adjacency(graph?.edges ?? []), [graph]);
  const dependents = useMemo(
    () => (graph && selectedId ? dependentsOf(graph.edges, selectedId) : []),
    [graph, selectedId],
  );

  const select = useCallback(
    (conceptId: string) => {
      setSelectedId(conceptId);
      setSaveError("");
      const params = new URLSearchParams(searchParams.toString());
      if (conceptId) params.set("focus", conceptId);
      else params.delete("focus");
      const query = params.toString();
      router.replace(`${pathname}${query ? `?${query}` : ""}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  /** Selecting a concept a filter hid clears the filter, so the node exists. */
  const focusConcept = useCallback(
    (conceptId: string) => {
      if (!conceptsById[conceptId]) return;
      if (!visible.some(row => row.id === conceptId)) {
        setFilters(EMPTY_FILTERS);
        setView("graph");
      }
      select(conceptId);
    },
    [conceptsById, select, visible],
  );

  const setLevel = useCallback(
    async (conceptId: string, level: ConceptLevel) => {
      if (!graph) return;
      const previous = graph;
      setGraph(withConceptLevel(graph, conceptId, level));
      setSaving(true);
      setSaveError("");
      try {
        const saved = await patchConceptProgress(conceptId, level);
        setGraph(current =>
          current
            ? {
                ...current,
                concepts: current.concepts.map(row =>
                  row.id === conceptId ? saved.concept : row,
                ),
                stats: saved.stats,
              }
            : current,
        );
      } catch (caught: unknown) {
        setGraph(previous);
        setSaveError(caught instanceof Error ? caught.message : copy.saveFailed);
      } finally {
        setSaving(false);
      }
    },
    [copy.saveFailed, graph],
  );

  const explain = useCallback(
    (concept: ConceptNode) => {
      openChatWithPrompt(router.push, conceptExplainPrompt(concept, zh));
    },
    [router, zh],
  );
  const contrast = useCallback(
    (left: ConceptNode, rightId: string) => {
      const other = conceptsById[rightId];
      if (!other) return;
      openChatWithPrompt(router.push, conceptContrastPrompt(left, other, zh));
    },
    [conceptsById, router, zh],
  );

  if (loading && !graph) {
    return (
      <FeaturePage>
        <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">{copy.loading}</p>
      </FeaturePage>
    );
  }

  if (error && !graph) {
    return (
      <FeaturePage>
        <div className="my-10 flex flex-col items-center gap-3 rounded-xl border border-dashed border-[var(--border)] px-6 py-12 text-center">
          <AlertCircle className="text-[var(--destructive)]" size={20} />
          <p className="text-sm text-[var(--foreground)]">{copy.loadFailed}</p>
          <p className="max-w-md text-xs text-[var(--muted-foreground)]">{error}</p>
          <button
            type="button"
            onClick={retry}
            className="mt-1 inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs hover:bg-[var(--muted)]"
          >
            <RefreshCw size={13} /> {copy.retry}
          </button>
        </div>
      </FeaturePage>
    );
  }

  if (unconfigured || !graph) {
    return (
      <FeaturePage>
        <Link
          href={scopedUrl("/learning")}
          className="mb-5 inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <ArrowLeft size={14} /> {copy.backToLearning}
        </Link>
        <PageHeader title={copy.conceptGraph} description={copy.conceptSubtitle} />
        <div className="rounded-xl border border-dashed border-[var(--border)] px-6 py-12 text-center">
          <p className="text-sm text-[var(--foreground)]">{copy.conceptEmpty}</p>
          <p className="mt-2 text-xs text-[var(--muted-foreground)]">{copy.conceptEmptyHint}</p>
        </div>
      </FeaturePage>
    );
  }

  const selected = selectedId ? conceptsById[selectedId] : undefined;
  const levels = graph.stats.levels ?? countsByLevel(graph.concepts);
  const filtered = filters.level !== null || !!filters.cluster || filters.blockedOnly || !!filters.query;

  return (
    <FeaturePage>
      <PageBarSlot name="instance">
        <span className="dt-crumb is-instance dt-crumb-tail">{copy.conceptGraph}</span>
      </PageBarSlot>

      <PageHeader
        title={copy.conceptGraph}
        description={fill(copy.conceptSubtitle, {
          concepts: graph.stats.total,
          clusters: graph.clusters.length,
        })}
        meta={
          graph.course.semester ? (
            <span className="text-xs text-[var(--muted-foreground)]">{graph.course.semester}</span>
          ) : null
        }
      />

      <CourseSurfaceTabs active="concepts" concepts={graph.stats.total} copy={copy} />

      <div className="mb-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {copy.levels.map((label, index) => {
          const level = index as ConceptLevel;
          const active = filters.level === level;
          return (
            <button
              key={level}
              type="button"
              onClick={() => setFilters(current => ({ ...current, level: active ? null : level }))}
              aria-pressed={active}
              aria-label={`${label} ${levels[level]}`}
              className={`rounded-xl border px-3 py-2 text-left transition-colors ${
                active
                  ? "border-[var(--foreground)]/25 bg-[var(--muted)]"
                  : "border-[var(--border)] hover:bg-[var(--muted)]/60"
              }`}
            >
              <span className="block text-[11px] text-[var(--muted-foreground)]">{label}</span>
              <span className="mt-0.5 block text-lg font-semibold text-[var(--foreground)]">
                {levels[level]}
              </span>
            </button>
          );
        })}
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => setFilters(current => ({ ...current, cluster: "" }))}
          aria-pressed={!filters.cluster}
          className={chipClass(!filters.cluster)}
        >
          {copy.filterAllClusters} {graph.stats.total}
        </button>
        {graph.clusters.map((cluster, index) => {
          const active = filters.cluster === cluster.id;
          return (
            <button
              key={cluster.id}
              type="button"
              onClick={() =>
                setFilters(current => ({ ...current, cluster: active ? "" : cluster.id }))
              }
              aria-pressed={active}
              className={chipClass(active)}
            >
              <span
                aria-hidden
                className="mr-1 inline-block size-1.5 rounded-full align-middle"
                style={{ background: clusterColor(cluster, index) }}
              />
              {cluster.zh || cluster.id}
            </button>
          );
        })}
        <button
          type="button"
          onClick={() => setFilters(current => ({ ...current, blockedOnly: !current.blockedOnly }))}
          aria-pressed={filters.blockedOnly}
          className={chipClass(filters.blockedOnly)}
        >
          {copy.filterBlocked}
        </button>
        <span className="mx-1 hidden h-4 w-px bg-[var(--border)] sm:block" />
        <label className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2 py-1 text-xs">
          <Search size={12} className="text-[var(--muted-foreground)]" />
          <input
            type="search"
            value={filters.query}
            onChange={event =>
              setFilters(current => ({ ...current, query: event.target.value }))
            }
            placeholder={copy.searchConcepts}
            aria-label={copy.conceptSearch}
            className="w-32 bg-transparent text-xs text-[var(--foreground)] outline-none placeholder:text-[var(--muted-foreground)] sm:w-44"
          />
        </label>
        <div className="ml-auto flex items-center gap-1">
          {filtered ? (
            <button
              type="button"
              onClick={() => setFilters(EMPTY_FILTERS)}
              className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
            >
              <X size={11} /> {copy.clearFilters}
            </button>
          ) : null}
          <div className="flex overflow-hidden rounded-full border border-[var(--border)]">
            <button
              type="button"
              onClick={() => setView("graph")}
              aria-pressed={view === "graph"}
              className={toggleClass(view === "graph")}
            >
              <Network size={12} /> {copy.viewGraph}
            </button>
            <button
              type="button"
              onClick={() => setView("list")}
              aria-pressed={view === "list"}
              className={toggleClass(view === "list")}
            >
              <List size={12} /> {copy.viewList}
            </button>
          </div>
        </div>
      </div>

      {visible.length === 0 ? (
        <p className="py-12 text-center text-sm text-[var(--muted-foreground)]">{copy.noMatches}</p>
      ) : (
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
          <div className="min-w-0">
            {view === "graph" ? (
              <ConceptGraphCanvas
                layout={layout}
                concepts={conceptsById}
                edges={graph.edges}
                copy={copy}
                selectedId={selectedId}
                onSelect={select}
              />
            ) : (
              <ConceptList
                concepts={visible}
                colours={colours}
                neighbours={neighbours}
                copy={copy}
                selectedId={selectedId}
                onSelect={select}
              />
            )}
          </div>
          {selected ? (
            <ConceptDetail
              concept={selected}
              concepts={conceptsById}
              colors={colours}
              dependents={dependents}
              copy={copy}
              zh={zh}
              busy={saving}
              error={saveError}
              onSelect={focusConcept}
              onLevel={level => void setLevel(selected.id, level)}
              onExplain={() => explain(selected)}
              onContrast={otherId => contrast(selected, otherId)}
              onClose={() => select("")}
            />
          ) : (
            <aside className="rounded-xl border border-dashed border-[var(--border)] px-4 py-8 text-center text-[12.5px] text-[var(--muted-foreground)]">
              {copy.selectionHint}
            </aside>
          )}
        </div>
      )}
    </FeaturePage>
  );
}

function chipClass(active: boolean): string {
  return `rounded-full border px-2.5 py-1 text-xs transition-colors ${
    active
      ? "border-[var(--foreground)]/25 bg-[var(--foreground)] text-[var(--background)]"
      : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
  }`;
}

function toggleClass(active: boolean): string {
  return `inline-flex items-center gap-1 px-2 py-1 text-[11.5px] transition-colors ${
    active
      ? "bg-[var(--foreground)] text-[var(--background)]"
      : "text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
  }`;
}

function ConceptList({
  concepts,
  colours,
  neighbours,
  copy,
  selectedId,
  onSelect,
}: {
  concepts: ConceptNode[];
  colours: Record<string, string>;
  neighbours: Record<string, string[]>;
  copy: CourseMapCopy;
  selectedId: string;
  onSelect: (conceptId: string) => void;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)]">
      <table className="w-full text-left text-[12.5px]">
        <thead className="bg-[var(--muted)]/50 text-[11px] text-[var(--muted-foreground)]">
          <tr>
            <th className="px-3 py-2 font-medium">{copy.conceptTable}</th>
            <th className="hidden px-3 py-2 font-medium sm:table-cell">{copy.conceptSearch}</th>
            <th className="px-3 py-2 font-medium">{copy.lecture}</th>
            <th className="px-3 py-2 font-medium">{copy.levelHeading}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border)]">
          {concepts.map(concept => {
            const selected = concept.id === selectedId;
            const linked = neighbours[concept.id] ?? [];
            return (
              <tr
                key={concept.id}
                tabIndex={0}
                aria-selected={selected}
                data-concept={concept.id}
                onClick={() => onSelect(concept.id)}
                onKeyDown={event => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onSelect(concept.id);
                  }
                }}
                className={`cursor-pointer transition-colors ${
                  selected ? "bg-[var(--muted)]" : "hover:bg-[var(--muted)]/50"
                }`}
              >
                <td className="px-3 py-2">
                  <span className="flex items-center gap-1.5">
                    <span
                      aria-hidden
                      className="inline-block size-2 shrink-0 rounded-full"
                      style={{ background: colours[concept.cluster] ?? "var(--primary)" }}
                    />
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-[var(--foreground)]">
                        {concept.zh || concept.en || concept.id}
                      </span>
                      {concept.en && concept.en !== concept.zh ? (
                        <span className="block truncate text-[10.5px] text-[var(--muted-foreground)]">
                          {concept.en}
                        </span>
                      ) : null}
                    </span>
                  </span>
                </td>
                <td className="hidden px-3 py-2 text-[11px] text-[var(--muted-foreground)] sm:table-cell">
                  {concept.cluster_zh || concept.cluster}
                  {linked.length ? ` · ${linked.length}` : ""}
                </td>
                <td className="px-3 py-2 font-mono text-[11px] text-[var(--muted-foreground)]">
                  {concept.lecture ? `L${String(concept.lecture).padStart(2, "0")}` : "—"}
                </td>
                <td className="px-3 py-2">
                  <span
                    className={`inline-flex rounded-full px-2 py-0.5 text-[10.5px] ${
                      concept.level >= 2
                        ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                        : concept.level === 1
                          ? "bg-[var(--primary)]/15 text-[var(--foreground)]"
                          : "bg-[var(--muted)] text-[var(--muted-foreground)]"
                    }`}
                  >
                    {copy.levels[concept.level]}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
