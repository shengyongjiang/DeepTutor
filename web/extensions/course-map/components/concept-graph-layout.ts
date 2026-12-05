/**
 * The concept graph's geometry, kept out of the component.
 *
 * A course's concept graph is a few dozen nodes; what makes it readable is not
 * a force simulation but a fixed band per cluster, nodes placed on a grid
 * inside it, and the same node always landing in the same place. Everything
 * here is a pure function of the data, so the layout can be asserted in a test
 * and a re-render never shuffles the picture under the learner's cursor.
 */
import type {
  ConceptCluster,
  ConceptLevel,
  ConceptNode,
  ConceptGraphOverview,
  ConceptEdge,
} from "@/extensions/course-map/api";

export const GRAPH_WIDTH = 1240;
/** Room for a band's label on the left before its first node column. */
const BAND_LABEL_WIDTH = 112;
const ROW_HEIGHT = 74;
const BAND_HEADER = 46;
const BAND_PAD = 10;
const BAND_GAP = 14;
const MAX_COLUMNS = 8;
const MIN_RADIUS = 9;
const MAX_RADIUS_GROWTH = 4;

/** Band accents when a course declares no colour of its own. */
export const CLUSTER_FALLBACK_COLORS = [
  "#6ea8fe",
  "#4dd4ac",
  "#f0a35e",
  "#b48ef7",
  "#f2789f",
  "#5ad1e6",
  "#e2c044",
  "#94a3b8",
];

export interface LayoutBand {
  id: string;
  zh: string;
  en: string;
  color: string;
  y: number;
  height: number;
  count: number;
}

export interface LayoutNode {
  id: string;
  /** Truncated label drawn under the node. */
  label: string;
  x: number;
  y: number;
  r: number;
  cluster: string;
  color: string;
}

export interface LayoutEdge {
  id: string;
  source: string;
  target: string;
  kind: "pre" | "vs";
  path: string;
}

export interface ConceptLayout {
  width: number;
  height: number;
  bands: LayoutBand[];
  nodes: LayoutNode[];
  byId: Record<string, LayoutNode>;
  edges: LayoutEdge[];
}

/** A course-declared colour, or the palette's colour for this band's place. */
export function clusterColor(cluster: ConceptCluster | undefined, index: number): string {
  const declared = cluster?.color?.trim();
  if (declared) return declared;
  return CLUSTER_FALLBACK_COLORS[index % CLUSTER_FALLBACK_COLORS.length];
}

function labelOf(concept: ConceptNode): string {
  const text = concept.zh || concept.en || concept.id;
  return text.length > 9 ? `${text.slice(0, 9)}…` : text;
}

/** Deterministic or not at all: locale-aware comparison differs per browser. */
function compareText(left: string, right: string): number {
  if (left === right) return 0;
  return left < right ? -1 : 1;
}

function round(value: number): number {
  return Math.round(value * 10) / 10;
}

/** A gentle curve between two nodes, bowed away from the band it crosses. */
export function edgePath(from: LayoutNode, to: LayoutNode): string {
  const dip = Math.min(80, Math.abs(from.y - to.y) * 0.12 + 12);
  const midX = (from.x + to.x) / 2 + (from.x < to.x ? -dip : dip);
  const midY = (from.y + to.y) / 2;
  return `M${round(from.x)},${round(from.y)} Q${round(midX)},${round(midY)} ${round(to.x)},${round(to.y)}`;
}

/** How many edges touch each concept, for the node's radius. */
export function degrees(edges: ConceptEdge[]): Record<string, number> {
  const out: Record<string, number> = {};
  for (const edge of edges) {
    out[edge.source] = (out[edge.source] ?? 0) + 1;
    out[edge.target] = (out[edge.target] ?? 0) + 1;
  }
  return out;
}

/**
 * Lay out every concept, grouped into one band per cluster.
 *
 * Concepts whose cluster the course never declared still get a band, appended
 * in the order they appear, so a half-imported map draws rather than vanishing.
 */
export function layoutConceptGraph(
  concepts: ConceptNode[],
  clusters: ConceptCluster[],
  edges: ConceptEdge[] = [],
  colors: Record<string, string> = {},
): ConceptLayout {
  const order: string[] = [];
  const byCluster = new Map<string, ConceptNode[]>();
  for (const concept of concepts) {
    const key = concept.cluster ?? "";
    if (!byCluster.has(key)) {
      byCluster.set(key, []);
      order.push(key);
    }
    byCluster.get(key)!.push(concept);
  }
  const declared = new Map(clusters.map(cluster => [cluster.id, cluster]));
  const bands: string[] = [];
  for (const cluster of clusters) {
    if (byCluster.has(cluster.id)) bands.push(cluster.id);
  }
  for (const key of order) {
    if (!declared.has(key)) bands.push(key);
  }

  const nodeDegrees = degrees(edges);
  const nodes: LayoutNode[] = [];
  const laidBands: LayoutBand[] = [];
  let y = BAND_PAD;

  bands.forEach((key, bandIndex) => {
    const list = [...(byCluster.get(key) ?? [])].sort(
      (left, right) =>
        left.lecture - right.lecture || compareText(left.zh || left.en, right.zh || right.en),
    );
    const cluster = declared.get(key);
    // The page resolves one colour per cluster up front, so a band keeps its
    // colour while filtering, and the drawer can never disagree with it.
    const color = colors[key] ?? clusterColor(cluster, bandIndex);
    const columns = Math.min(MAX_COLUMNS, Math.max(3, Math.ceil(list.length / 3)));
    const rows = Math.ceil(list.length / columns);
    const usable = GRAPH_WIDTH - BAND_LABEL_WIDTH - 40;
    const gapX = columns > 1 ? usable / (columns - 1) : 0;
    const height = BAND_HEADER + rows * ROW_HEIGHT;
    laidBands.push({
      id: key,
      zh: cluster?.zh || key,
      en: cluster?.en || "",
      color,
      y,
      height,
      count: list.length,
    });
    list.forEach((concept, index) => {
      const column = index % columns;
      const row = Math.floor(index / columns);
      const degree = nodeDegrees[concept.id] ?? 0;
      nodes.push({
        id: concept.id,
        label: labelOf(concept),
        x: round(BAND_LABEL_WIDTH + column * gapX),
        y: round(y + BAND_HEADER + row * ROW_HEIGHT),
        r: MIN_RADIUS + Math.min(MAX_RADIUS_GROWTH, degree),
        cluster: key,
        color,
      });
    });
    y += height + BAND_GAP;
  });

  const byId: Record<string, LayoutNode> = {};
  for (const node of nodes) byId[node.id] = node;
  const drawn: LayoutEdge[] = [];
  for (const edge of edges) {
    const from = byId[edge.source];
    const to = byId[edge.target];
    if (!from || !to) continue;
    drawn.push({
      id: `${edge.kind}:${edge.source}:${edge.target}`,
      source: edge.source,
      target: edge.target,
      kind: edge.kind,
      path: edgePath(from, to),
    });
  }

  return {
    width: GRAPH_WIDTH,
    height: Math.max(y + BAND_PAD, 160),
    bands: laidBands,
    nodes,
    byId,
    edges: drawn,
  };
}

/** Who a concept is directly connected to, in either direction. */
export function adjacency(edges: ConceptEdge[]): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  const add = (key: string, value: string) => {
    const list = (out[key] ??= []);
    if (!list.includes(value)) list.push(value);
  };
  for (const edge of edges) {
    add(edge.source, edge.target);
    add(edge.target, edge.source);
  }
  return out;
}

/** Concepts that depend on this one (the reverse of ``pre``). */
export function dependentsOf(edges: ConceptEdge[], conceptId: string): string[] {
  return edges
    .filter(edge => edge.kind === "pre" && edge.source === conceptId)
    .map(edge => edge.target);
}

export interface ConceptFilters {
  level: ConceptLevel | null;
  cluster: string;
  blockedOnly: boolean;
  query: string;
}

export const EMPTY_FILTERS: ConceptFilters = {
  level: null,
  cluster: "",
  blockedOnly: false,
  query: "",
};

/** A concept nobody has looked at yet, or one whose lecture is a blocker. */
export function isWeakSpot(concept: ConceptNode): boolean {
  return concept.lecture_status === "blocked" || concept.level === 0;
}

export function matchesFilters(concept: ConceptNode, filters: ConceptFilters): boolean {
  if (filters.level !== null && concept.level !== filters.level) return false;
  if (filters.cluster && concept.cluster !== filters.cluster) return false;
  if (filters.blockedOnly && !isWeakSpot(concept)) return false;
  const query = filters.query.trim().toLowerCase();
  if (!query) return true;
  return [concept.zh, concept.en, concept.definition]
    .join("\n")
    .toLowerCase()
    .includes(query);
}

export function filterConcepts(
  concepts: ConceptNode[],
  filters: ConceptFilters,
): ConceptNode[] {
  return concepts.filter(concept => matchesFilters(concept, filters));
}

/** Only the edges both of whose ends are on screen. */
export function visibleEdges(
  edges: ConceptEdge[],
  visible: ConceptNode[],
): ConceptEdge[] {
  const ids = new Set(visible.map(concept => concept.id));
  return edges.filter(edge => ids.has(edge.source) && ids.has(edge.target));
}

/** Re-count the KPI strip after a level changes. */
export function countsByLevel(concepts: ConceptNode[]): [number, number, number, number] {
  const levels: [number, number, number, number] = [0, 0, 0, 0];
  for (const concept of concepts) levels[concept.level] += 1;
  return levels;
}

/**
 * The optimistic write: the node and the KPIs update together, so a learner
 * never sees the drawer say 「能用」 while the counter still says otherwise.
 */
export function withConceptLevel(
  graph: ConceptGraphOverview,
  conceptId: string,
  level: ConceptLevel,
): ConceptGraphOverview {
  const concepts = graph.concepts.map(concept =>
    concept.id === conceptId ? { ...concept, level } : concept,
  );
  return {
    ...graph,
    concepts,
    stats: { ...graph.stats, levels: countsByLevel(concepts), total: concepts.length },
  };
}
