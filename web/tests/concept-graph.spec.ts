import { describe, expect, it } from "vitest";
import type {
  ConceptCluster,
  ConceptEdge,
  ConceptGraphOverview,
  ConceptNode,
} from "@/extensions/course-map/api";
import {
  CLUSTER_FALLBACK_COLORS,
  EMPTY_FILTERS,
  adjacency,
  clusterColor,
  countsByLevel,
  dependentsOf,
  filterConcepts,
  layoutConceptGraph,
  visibleEdges,
  withConceptLevel,
} from "@/extensions/course-map/components/concept-graph-layout";

function cluster(
  id: string,
  zh: string,
  order = 0,
  color = "",
): ConceptCluster {
  return { id, zh, en: `${id}-en`, color, order };
}

function concept(
  id: string,
  overrides: Partial<ConceptNode> = {},
): ConceptNode {
  return {
    id,
    zh: id,
    en: `${id}-en`,
    cluster: "base",
    cluster_zh: "基础",
    lecture: 1,
    lecture_title: "",
    lecture_status: "new",
    mastery_topic_id: "",
    reading_workspace_id: "",
    reading_material_id: "",
    has_raw_pdf: false,
    pages: [],
    definition: "",
    why: "",
    pre: [],
    vs: [],
    level: 0,
    ...overrides,
  };
}

const CLUSTERS = [cluster("base", "基础", 0, "#111111"), cluster("cap", "能力", 1)];

const CONCEPTS = [
  concept("agent-loop", { zh: "智能体循环" }),
  concept("tool-use", { cluster: "cap", lecture: 2, level: 2 }),
  concept("planner", { cluster: "cap", lecture: 4, level: 1 }),
  concept("memory", { zh: "记忆机制", level: 3 }),
];

const EDGES: ConceptEdge[] = [
  { source: "agent-loop", target: "tool-use", kind: "pre" },
  { source: "tool-use", target: "planner", kind: "pre" },
  { source: "agent-loop", target: "memory", kind: "vs" },
];

describe("concept graph layout", () => {
  it("draws one band per declared cluster, in cluster order", () => {
    const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);

    expect(layout.bands.map(band => band.id)).toEqual(["base", "cap"]);
    expect(layout.bands.map(band => band.count)).toEqual([2, 2]);
    // A declared colour is used as-is; a missing one falls back per band index.
    expect(layout.bands[0].color).toBe("#111111");
    expect(layout.bands[1].color).toBe(CLUSTER_FALLBACK_COLORS[1]);
  });

  it("keeps a band's colour when the page resolves it up front", () => {
    // Filtering can empty a band, which would otherwise shift every fallback
    // colour below it; the page's resolved map keeps them steady.
    const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES, {
      base: "#111111",
      cap: "#222222",
    });

    expect(layout.bands.map(band => band.color)).toEqual(["#111111", "#222222"]);
    expect(layout.byId["tool-use"].color).toBe("#222222");
  });

  it("keeps an undeclared cluster's concepts rather than dropping them", () => {
    const layout = layoutConceptGraph(
      [...CONCEPTS, concept("rogue", { cluster: "unknown" })],
      CLUSTERS,
      EDGES,
    );

    expect(layout.bands.map(band => band.id)).toEqual(["base", "cap", "unknown"]);
    expect(layout.byId.rogue).toBeDefined();
  });

  it("places every node inside its own band and never twice", () => {
    const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);

    expect(layout.nodes).toHaveLength(CONCEPTS.length);
    for (const band of layout.bands) {
      const inside = layout.nodes.filter(node => node.cluster === band.id);
      expect(inside).toHaveLength(band.count);
      for (const node of inside) {
        expect(node.y).toBeGreaterThan(band.y);
        expect(node.y).toBeLessThan(band.y + band.height);
      }
    }
  });

  it("is deterministic: the same data always lands in the same place", () => {
    const first = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);
    const second = layoutConceptGraph(
      [...CONCEPTS].reverse(),
      CLUSTERS,
      EDGES,
    );

    expect(second.nodes.map(node => [node.id, node.x, node.y])).toEqual(
      first.nodes.map(node => [node.id, node.x, node.y]),
    );
  });

  it("grows a node by how many edges touch it", () => {
    const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);

    expect(layout.byId["agent-loop"].r).toBeGreaterThan(layout.byId.planner.r);
  });

  it("only draws edges whose ends are on screen, and names each one", () => {
    const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);

    expect(layout.edges.map(edge => edge.id)).toEqual([
      "pre:agent-loop:tool-use",
      "pre:tool-use:planner",
      "vs:agent-loop:memory",
    ]);
    expect(layout.edges[0].path.startsWith("M")).toBe(true);
    expect(visibleEdges(EDGES, CONCEPTS.filter(row => row.cluster === "cap"))).toEqual([
      EDGES[1],
    ]);
  });

  it("treats both edge kinds as neighbours, in both directions", () => {
    const links = adjacency(EDGES);

    expect(new Set(links["agent-loop"])).toEqual(new Set(["tool-use", "memory"]));
    expect(links.planner).toEqual(["tool-use"]);
    expect(dependentsOf(EDGES, "agent-loop")).toEqual(["tool-use"]);
    expect(dependentsOf(EDGES, "planner")).toEqual([]);
  });
});

describe("concept filters", () => {
  it("matches on the level, the cluster and the weak-spot toggle", () => {
    const weak = concept("weak", { cluster: "cap", lecture_status: "blocked", level: 3 });

    expect(filterConcepts(CONCEPTS, { ...EMPTY_FILTERS, level: 2 }).map(row => row.id)).toEqual([
      "tool-use",
    ]);
    expect(
      filterConcepts(CONCEPTS, { ...EMPTY_FILTERS, cluster: "base" }).map(row => row.id),
    ).toEqual(["agent-loop", "memory"]);
    // A blocked lecture counts as a weak spot even at a high mastery level.
    expect(
      filterConcepts([...CONCEPTS, weak], { ...EMPTY_FILTERS, blockedOnly: true }).map(
        row => row.id,
      ),
    ).toEqual(["agent-loop", "weak"]);
    expect(
      filterConcepts(CONCEPTS, { ...EMPTY_FILTERS, blockedOnly: true }).map(row => row.id),
    ).toEqual(["agent-loop"]);
    expect(filterConcepts(CONCEPTS, { ...EMPTY_FILTERS, level: 0 })).toHaveLength(1);
  });

  it("searches the Chinese name, the English name and the definition", () => {
    const rows = [
      concept("a", { zh: "智能体循环", definition: "观察 → 行动" }),
      concept("b", { zh: "工具调用", en: "Tool Use", definition: "调用外部能力" }),
    ];

    expect(filterConcepts(rows, { ...EMPTY_FILTERS, query: "循环" }).map(row => row.id)).toEqual([
      "a",
    ]);
    expect(filterConcepts(rows, { ...EMPTY_FILTERS, query: "tool" }).map(row => row.id)).toEqual([
      "b",
    ]);
    expect(filterConcepts(rows, { ...EMPTY_FILTERS, query: "外部" }).map(row => row.id)).toEqual([
      "b",
    ]);
  });
});

describe("concept mastery counts", () => {
  it("re-counts the KPI strip after an optimistic level change", () => {
    const graph = {
      configured: true,
      course: {
        slug: "demo",
        name: "DEMO",
        title: "",
        semester: "",
        updated_at: "",
        course_url: "",
      },
      clusters: CLUSTERS,
      concepts: CONCEPTS,
      edges: EDGES,
      stats: { total: 4, levels: [1, 1, 1, 1] as [number, number, number, number], pre_edges: 2, vs_edges: 1 },
    } as ConceptGraphOverview;

    const next = withConceptLevel(graph, "agent-loop", 3);

    expect(next.concepts.find(row => row.id === "agent-loop")!.level).toBe(3);
    expect(next.stats.levels).toEqual([0, 1, 1, 2]);
    expect(next.stats.total).toBe(4);
    expect(countsByLevel(next.concepts)).toEqual([0, 1, 1, 2]);
    // The original document is not mutated: a failed save restores it.
    expect(graph.concepts.find(row => row.id === "agent-loop")!.level).toBe(0);
  });
});

describe("cluster colours", () => {
  it("prefers the course's colour and falls back to the palette", () => {
    expect(clusterColor(cluster("base", "基础", 0, "#123456"), 3)).toBe("#123456");
    expect(clusterColor(undefined, 0)).toBe(CLUSTER_FALLBACK_COLORS[0]);
    expect(clusterColor(undefined, CLUSTER_FALLBACK_COLORS.length)).toBe(CLUSTER_FALLBACK_COLORS[0]);
    expect(clusterColor(cluster("base", "基础"), 2)).toBe(CLUSTER_FALLBACK_COLORS[2]);
  });
});
