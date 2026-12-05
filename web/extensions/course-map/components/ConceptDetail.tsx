"use client";

import Link from "next/link";
import { ExternalLink, GraduationCap, MessageSquare, Sparkles, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  lectureSlidesPdfUrl,
  readingMaterialRoute,
  type ConceptLevel,
  type ConceptNode,
} from "@/extensions/course-map/api";
import { masteryTopicRoute } from "@/lib/learning-routes";
import { scopedUrl } from "@/lib/workspace-scope";
import { cn } from "@/shared/ui/styles";
import type { CourseMapCopy } from "./copy";
import { StatusPill } from "./ui";

const LEVELS: ConceptLevel[] = [0, 1, 2, 3];

export interface ConceptDetailProps {
  concept: ConceptNode;
  /** Every concept by id, so a neighbour chip can name its own band. */
  concepts: Record<string, ConceptNode>;
  /** Cluster id -> accent colour, resolved once by the page. */
  colors: Record<string, string>;
  /** Concepts that list this one as a prerequisite. */
  dependents: string[];
  copy: CourseMapCopy;
  zh: boolean;
  busy: boolean;
  error: string;
  onSelect: (conceptId: string) => void;
  onLevel: (level: ConceptLevel) => void;
  onExplain: () => void;
  onContrast: (otherId: string) => void;
  onClose: () => void;
}

/**
 * One concept in full: what it means, why it gets its own card, where it is on
 * the slides, what it needs first, what it is easily confused with, and the
 * two things this app can do that a static poster cannot — send the learner to
 * a grounded explanation, or set one concept against its neighbour.
 */
export function ConceptDetail({
  concept,
  concepts,
  colors,
  dependents,
  copy,
  zh,
  busy,
  error,
  onSelect,
  onLevel,
  onExplain,
  onContrast,
  onClose,
}: ConceptDetailProps) {
  const { t } = useTranslation();
  const lectureHref = concept.lecture ? scopedUrl(`/ext/course-map/lectures/${concept.lecture}`) : "";
  const pages = concept.pages ?? [];
  const related = (ids: string[]) => ids.map(id => concepts[id]).filter(Boolean);
  const accent = conceptClusterColor(concept, colors);

  return (
    <aside
      aria-label={copy.conceptGraph}
      className="flex min-h-0 min-w-0 flex-col gap-4 rounded-xl border border-[var(--border)] bg-[var(--card)] p-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-8rem)] lg:overflow-y-auto"
    >
      <header className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
            <span
              className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px]"
              style={{
                borderColor: `${accent}66`,
                background: `${accent}1a`,
                color: accent,
              }}
            >
              {concept.cluster_zh || concept.cluster}
            </span>
            {lectureHref ? (
              <Link
                href={lectureHref}
                className="rounded-full border border-[var(--border)] px-2 py-0.5 font-mono text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              >
                {`L${String(concept.lecture).padStart(2, "0")}`}
              </Link>
            ) : null}
            <StatusPill status={concept.lecture_status} label={copy.status[concept.lecture_status]} />
          </div>
          <h2 className="text-[17px] font-semibold leading-snug text-[var(--foreground)]">
            {concept.zh || concept.en || concept.id}
          </h2>
          {concept.en && concept.en !== concept.zh ? (
            <p className="mt-0.5 font-mono text-[11.5px] text-[var(--muted-foreground)]">
              {concept.en}
            </p>
          ) : null}
          {concept.lecture_title ? (
            <p className="mt-1 truncate text-[11.5px] text-[var(--muted-foreground)]">
              {concept.lecture_title}
            </p>
          ) : null}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("Close")}
          className="rounded-md p-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
        >
          <X size={15} />
        </button>
      </header>

      <section aria-label={copy.levelHeading}>
        <p className="mb-1.5 text-[11px] font-medium text-[var(--muted-foreground)]">
          {copy.levelHeading}
        </p>
        <div className="flex flex-wrap gap-1.5">
          {LEVELS.map(level => {
            const active = concept.level === level;
            return (
              <button
                key={level}
                type="button"
                onClick={() => onLevel(level)}
                disabled={busy}
                aria-pressed={active}
                className={cn(
                  "rounded-full border px-2.5 py-1 text-[11.5px] transition-colors disabled:opacity-60",
                  active
                    ? "border-[var(--foreground)]/30 bg-[var(--foreground)] text-[var(--background)]"
                    : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--muted)]",
                )}
              >
                {copy.levels[level]}
              </button>
            );
          })}
        </div>
        <p className="mt-1.5 text-[10.5px] text-[var(--muted-foreground)]">
          {copy.levelHints[concept.level]}
        </p>
        {error ? <p className="mt-1 text-[11px] text-[var(--destructive)]">{error}</p> : null}
      </section>

      {concept.definition ? (
        <section>
          <p className="mb-1 text-[11px] font-medium text-[var(--muted-foreground)]">
            {copy.definition}
          </p>
          <p className="whitespace-pre-line text-[13px] leading-relaxed text-[var(--foreground)]">
            {concept.definition}
          </p>
        </section>
      ) : null}

      {concept.why ? (
        <section
          className="border-l-2 pl-2.5"
          style={{ borderColor: accent }}
        >
          <p className="mb-1 text-[11px] font-medium text-[var(--muted-foreground)]">{copy.why}</p>
          <p className="text-[12.5px] leading-relaxed text-[var(--foreground)]">{concept.why}</p>
        </section>
      ) : null}

      <section>
        <p className="mb-1.5 text-[11px] font-medium text-[var(--muted-foreground)]">
          {copy.jumpPages}
        </p>
        {pages.length === 0 ? (
          <p className="text-[11.5px] text-[var(--muted-foreground)]">{copy.conceptMissingPage}</p>
        ) : (
          <div className="flex flex-wrap items-center gap-1.5">
            {pages.map(page => {
              const reading = readingMaterialRoute(
                concept.reading_workspace_id,
                concept.reading_material_id,
                page,
              );
              const raw = concept.has_raw_pdf
                ? `${lectureSlidesPdfUrl(concept.lecture)}#page=${page}`
                : "";
              const href = reading || raw;
              if (!href) {
                return (
                  <span
                    key={page}
                    className="rounded-md bg-[var(--muted)] px-1.5 py-0.5 text-[11px] text-[var(--muted-foreground)]"
                  >
                    {`p.${page}`}
                  </span>
                );
              }
              return (
                <span key={page} className="inline-flex items-center">
                  <a
                    href={href}
                    target="_blank"
                    rel="noreferrer noopener"
                    aria-label={`${reading ? copy.openInReading : copy.notInReading} · p.${page}`}
                    className="rounded-l-md bg-[var(--muted)] px-1.5 py-0.5 text-[11px] text-[var(--foreground)] hover:bg-[var(--accent)]"
                  >
                    {`p.${page}`}
                  </a>
                  {reading && raw ? (
                    <a
                      href={raw}
                      target="_blank"
                      rel="noreferrer noopener"
                      aria-label={`${copy.rawPdf} · p.${page}`}
                      className="rounded-r-md border-l border-[var(--border)] bg-[var(--muted)] px-1 py-0.5 text-[var(--muted-foreground)] hover:bg-[var(--accent)]"
                    >
                      <ExternalLink size={10} />
                    </a>
                  ) : null}
                </span>
              );
            })}
          </div>
        )}
      </section>

      <NeighbourSection
        title={copy.prerequisites}
        rows={related(concept.pre)}
        colors={colors}
        onSelect={onSelect}
      />

      <section>
        <p className="mb-1.5 text-[11px] font-medium text-[var(--muted-foreground)]">
          {copy.contrasts}
        </p>
        {related(concept.vs).length === 0 ? (
          <p className="text-[11.5px] text-[var(--muted-foreground)]">—</p>
        ) : (
          <ul className="space-y-1.5">
            {related(concept.vs).map(other => (
              <li key={other.id} className="flex items-center gap-1.5">
                <NeighbourChip concept={other} colors={colors} onSelect={onSelect} />
                <button
                  type="button"
                  onClick={() => onContrast(other.id)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-full border border-[var(--border)] px-2 py-0.5 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
                >
                  <Sparkles size={10} />
                  {copy.aiContrast}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <NeighbourSection
        title={copy.unlockedConcepts}
        rows={related(dependents)}
        colors={colors}
        onSelect={onSelect}
      />

      <div className="mt-auto flex flex-col gap-1.5 border-t border-[var(--border)] pt-3">
        <button
          type="button"
          onClick={onExplain}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-2 text-[12.5px] font-medium text-[var(--primary-foreground)] hover:opacity-90"
        >
          <MessageSquare size={13} />
          {copy.aiExplain}
        </button>
        {concept.mastery_topic_id ? (
          <Link
            href={masteryTopicRoute(concept.mastery_topic_id)}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-2 text-[12.5px] text-[var(--foreground)] hover:bg-[var(--muted)]"
          >
            <GraduationCap size={13} />
            {copy.aiGuidedLecture}
          </Link>
        ) : (
          <p className="text-center text-[11px] text-[var(--muted-foreground)]">
            {copy.noMasteryTopic}
          </p>
        )}
        {busy ? (
          <p className="text-center text-[10.5px] text-[var(--muted-foreground)]">{copy.saving}</p>
        ) : null}
      </div>
    </aside>
  );
}

function conceptClusterColor(
  concept: ConceptNode,
  colors: Record<string, string>,
): string {
  // The canvas paints the band's colour; the drawer resolves the same colour
  // from the page so the two never disagree, then falls back to the theme.
  return colors[concept.cluster] || "var(--primary)";
}

function NeighbourSection({
  title,
  rows,
  colors,
  onSelect,
}: {
  title: string;
  rows: ConceptNode[];
  colors: Record<string, string>;
  onSelect: (conceptId: string) => void;
}) {
  return (
    <section>
      <p className="mb-1.5 text-[11px] font-medium text-[var(--muted-foreground)]">{title}</p>
      {rows.length === 0 ? (
        <p className="text-[11.5px] text-[var(--muted-foreground)]">—</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {rows.map(row => (
            <NeighbourChip key={row.id} concept={row} colors={colors} onSelect={onSelect} />
          ))}
        </div>
      )}
    </section>
  );
}

function NeighbourChip({
  concept,
  colors,
  onSelect,
}: {
  concept: ConceptNode;
  colors: Record<string, string>;
  onSelect: (conceptId: string) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(concept.id)}
      className="inline-flex min-w-0 items-center gap-1 rounded-full border border-[var(--border)] px-2 py-0.5 text-[11.5px] text-[var(--foreground)] hover:bg-[var(--muted)]"
    >
      <span
        aria-hidden
        className="inline-block size-1.5 shrink-0 rounded-full"
        style={{ background: conceptClusterColor(concept, colors) }}
      />
      <span className="truncate">{concept.zh || concept.en || concept.id}</span>
    </button>
  );
}
