"use client";

import { useMemo, useState } from "react";
import { Maximize2, Minus, Plus } from "lucide-react";
import type { ConceptEdge, ConceptNode } from "@/extensions/course-map/api";
import { cn } from "@/shared/ui/styles";
import type { CourseMapCopy } from "./copy";
import { adjacency, type ConceptLayout } from "./concept-graph-layout";

const ZOOM_STEPS = [0.7, 0.85, 1, 1.25, 1.5];

export interface ConceptGraphCanvasProps {
  layout: ConceptLayout;
  concepts: Record<string, ConceptNode>;
  edges: ConceptEdge[];
  copy: CourseMapCopy;
  selectedId: string;
  onSelect: (conceptId: string) => void;
}

/**
 * The graph itself: bands, curved edges and one group per concept.
 *
 * Hovering or selecting a concept keeps it and its direct neighbours at full
 * strength and fades everything else, which is how a 65-node course stays
 * readable without hiding any of it. Nothing here scrolls the page: the canvas
 * scrolls inside its own box, and zoom widens the drawing rather than shrinking
 * the labels, so a narrow screen pans instead of turning the text to dust.
 */
export function ConceptGraphCanvas({
  layout,
  concepts,
  edges,
  copy,
  selectedId,
  onSelect,
}: ConceptGraphCanvasProps) {
  const [hovered, setHovered] = useState("");
  const [zoomIndex, setZoomIndex] = useState(2);
  const zoom = ZOOM_STEPS[zoomIndex];
  const neighbours = useMemo(() => adjacency(edges), [edges]);
  const active = hovered || selectedId;
  const highlighted = useMemo(() => {
    if (!active) return null;
    return new Set([active, ...(neighbours[active] ?? [])]);
  }, [active, neighbours]);

  const setZoom = (delta: number) =>
    setZoomIndex(index => Math.min(ZOOM_STEPS.length - 1, Math.max(0, index + delta)));

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)]">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-[var(--border)] px-3 py-2">
        <ul className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[var(--muted-foreground)]">
          {layout.bands.map(band => (
            <li key={band.id} className="inline-flex items-center gap-1">
              <span
                aria-hidden
                className="inline-block size-2 rounded-full"
                style={{ background: band.color }}
              />
              {band.zh}
              <span className="text-[10px] opacity-60">{band.count}</span>
            </li>
          ))}
        </ul>
        <div className="flex items-center gap-3 text-[11px] text-[var(--muted-foreground)]">
          <span className="inline-flex items-center gap-1">
            <svg width="22" height="8" aria-hidden>
              <line x1="0" y1="4" x2="22" y2="4" stroke="var(--foreground)" strokeOpacity="0.35" />
            </svg>
            {copy.legendPre}
          </span>
          <span className="inline-flex items-center gap-1">
            <svg width="22" height="8" aria-hidden>
              <line
                x1="0"
                y1="4"
                x2="22"
                y2="4"
                stroke="var(--primary)"
                strokeOpacity="0.7"
                strokeDasharray="3 4"
              />
            </svg>
            {copy.legendVs}
          </span>
          <span className="inline-flex items-center gap-1">
            <span aria-hidden className="inline-block size-2.5 rounded-full border border-dashed border-amber-500" />
            {copy.legendBlocked}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setZoom(-1)}
              disabled={zoomIndex === 0}
              aria-label={copy.zoomOut}
              className="rounded-md border border-[var(--border)] p-1 disabled:opacity-40 hover:bg-[var(--muted)]"
            >
              <Minus size={12} />
            </button>
            <button
              type="button"
              onClick={() => setZoomIndex(2)}
              aria-label={copy.zoomReset}
              className="rounded-md border border-[var(--border)] px-1.5 py-1 hover:bg-[var(--muted)]"
            >
              <Maximize2 size={12} />
            </button>
            <button
              type="button"
              onClick={() => setZoom(1)}
              disabled={zoomIndex === ZOOM_STEPS.length - 1}
              aria-label={copy.zoomIn}
              className="rounded-md border border-[var(--border)] p-1 disabled:opacity-40 hover:bg-[var(--muted)]"
            >
              <Plus size={12} />
            </button>
            <span className="ml-1 w-9 text-right tabular-nums">{Math.round(zoom * 100)}%</span>
          </div>
        </div>
      </div>

      <div className="max-h-[72vh] overflow-auto overscroll-contain p-1">
        <svg
          role="img"
          aria-label={copy.conceptGraph}
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          width={layout.width * zoom}
          height={layout.height * zoom}
          className="block max-w-none"
        >
          <g>
            {layout.bands.map(band => (
              <g key={band.id}>
                <rect
                  x={0}
                  y={band.y - 6}
                  width={layout.width}
                  height={band.height}
                  rx={14}
                  fill={band.color}
                  fillOpacity={0.05}
                />
                <rect
                  x={0}
                  y={band.y - 6}
                  width={3.5}
                  height={band.height}
                  rx={1.75}
                  fill={band.color}
                  fillOpacity={0.6}
                />
                <text x={16} y={band.y + 20} fontSize={13} fontWeight={600} fill="var(--foreground)">
                  {band.zh}
                </text>
                <text x={16} y={band.y + 37} fontSize={10.5} fill="var(--muted-foreground)">
                  {[band.en, String(band.count)].filter(Boolean).join(" · ")}
                </text>
              </g>
            ))}
          </g>

          <g fill="none" strokeLinecap="round">
            {layout.edges.map(edge => {
              const touching = !!active && (edge.source === active || edge.target === active);
              const dim = !!highlighted && !touching;
              return (
                <path
                  key={edge.id}
                  d={edge.path}
                  stroke={edge.kind === "vs" ? "var(--primary)" : "var(--foreground)"}
                  strokeOpacity={edge.kind === "vs" ? (touching ? 0.9 : 0.5) : touching ? 0.85 : 0.22}
                  strokeWidth={touching ? 1.8 : 1.1}
                  strokeDasharray={edge.kind === "vs" ? "3 4" : undefined}
                  className={cn("transition-opacity", dim && "opacity-15")}
                />
              );
            })}
          </g>

          <g>
            {layout.nodes.map(node => {
              const concept = concepts[node.id];
              if (!concept) return null;
              const dim = !!highlighted && !highlighted.has(node.id);
              const blocked = concept.lecture_status === "blocked";
              const selected = node.id === selectedId;
              return (
                <g
                  key={node.id}
                  role="button"
                  tabIndex={0}
                  aria-label={`${concept.zh || concept.id} · ${copy.levels[concept.level]}`}
                  aria-pressed={selected}
                  data-concept={node.id}
                  data-dim={dim ? "true" : undefined}
                  transform={`translate(${node.x},${node.y})`}
                  onMouseEnter={() => setHovered(node.id)}
                  onMouseLeave={() => setHovered("")}
                  onFocus={() => setHovered(node.id)}
                  onBlur={() => setHovered("")}
                  onClick={() => onSelect(node.id)}
                  onKeyDown={event => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect(node.id);
                    }
                  }}
                  className={cn(
                    "cursor-pointer transition-opacity focus-visible:outline-none",
                    dim ? "opacity-20" : "opacity-100",
                  )}
                >
                  <title>{`${concept.zh || concept.id} · ${copy.levels[concept.level]}${
                    concept.lecture ? ` · L${String(concept.lecture).padStart(2, "0")}` : ""
                  }`}</title>
                  {blocked ? (
                    <circle
                      r={node.r + 5}
                      fill="none"
                      stroke="#f59e0b"
                      strokeOpacity={0.85}
                      strokeDasharray="2 3"
                      strokeWidth={1.2}
                    />
                  ) : null}
                  {concept.level === 0 ? (
                    <circle
                      r={node.r + 3}
                      fill="none"
                      stroke={node.color}
                      strokeOpacity={0.45}
                      strokeDasharray="1 3"
                      strokeWidth={1}
                    />
                  ) : null}
                  <circle
                    r={node.r}
                    fill={node.color}
                    fillOpacity={0.3 + concept.level * 0.2}
                    stroke={selected ? "var(--foreground)" : node.color}
                    strokeWidth={selected ? 2 : 1}
                    strokeOpacity={selected ? 0.9 : 0.85}
                  />
                  {concept.level > 0 ? (
                    <text
                      textAnchor="middle"
                      y={3}
                      fontSize={9}
                      fontWeight={700}
                      fill="var(--foreground)"
                      stroke="var(--card)"
                      strokeWidth={2.2}
                      paintOrder="stroke"
                    >
                      {concept.level}
                    </text>
                  ) : null}
                  <text
                    textAnchor="middle"
                    y={node.r + 14}
                    fontSize={10.5}
                    fill="var(--foreground)"
                    fillOpacity={0.82}
                    className="select-none"
                  >
                    {node.label}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>
    </div>
  );
}
