import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ConceptCluster, ConceptEdge, ConceptNode } from "@/extensions/course-map/api";
import { ConceptGraphCanvas } from "@/extensions/course-map/components/ConceptGraphCanvas";
import { courseMapCopy } from "@/extensions/course-map/components/copy";
import {
  CLUSTER_FALLBACK_COLORS,
  layoutConceptGraph,
} from "@/extensions/course-map/components/concept-graph-layout";

const copy = courseMapCopy("en");

const CLUSTERS: ConceptCluster[] = [
  { id: "base", zh: "基础", en: "Foundations", color: "#111111", order: 0 },
  { id: "cap", zh: "能力", en: "Capabilities", color: "", order: 1 },
];

function concept(id: string, zh: string, overrides: Partial<ConceptNode> = {}): ConceptNode {
  return {
    id,
    zh,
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

const CONCEPTS = [
  concept("agent-loop", "智能体循环"),
  concept("tool-use", "工具调用", { cluster: "cap", lecture: 2, level: 2 }),
  concept("planner", "规划", { cluster: "cap", lecture: 4, lecture_status: "blocked", level: 1 }),
];

const EDGES: ConceptEdge[] = [
  { source: "agent-loop", target: "tool-use", kind: "pre" },
  { source: "agent-loop", target: "planner", kind: "vs" },
];

function renderCanvas(selectedId = "") {
  const onSelect = vi.fn();
  const layout = layoutConceptGraph(CONCEPTS, CLUSTERS, EDGES);
  const byId = Object.fromEntries(CONCEPTS.map(row => [row.id, row]));
  const view = render(
    <ConceptGraphCanvas
      layout={layout}
      concepts={byId}
      edges={EDGES}
      copy={copy}
      selectedId={selectedId}
      onSelect={onSelect}
    />,
  );
  return { ...view, onSelect };
}

describe("concept graph canvas", () => {
  it("draws one interactive node per concept, labelled with its mastery", () => {
    renderCanvas();

    expect(screen.getAllByRole("button", { name: /智能体循环 · Not started/ })).toHaveLength(1);
    expect(screen.getByRole("button", { name: /工具调用 · Can explain/ })).toBeInTheDocument();
    expect(document.querySelectorAll("[data-concept]")).toHaveLength(3);
  });

  it("shows a legend above the canvas for both edge kinds and blocked lectures", () => {
    renderCanvas();

    expect(screen.getByText(copy.legendPre)).toBeInTheDocument();
    expect(screen.getByText(copy.legendVs)).toBeInTheDocument();
    expect(screen.getByText(copy.legendBlocked)).toBeInTheDocument();
    // Every band is named in the legend and again on the canvas.
    expect(screen.getAllByText("基础").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("能力").length).toBeGreaterThanOrEqual(1);
  });

  it("draws prerequisite edges solid and confusable edges dashed", () => {
    renderCanvas();

    const canvas = document.querySelector("svg[role='img']")!;
    expect(canvas.querySelectorAll("path[stroke-dasharray]")).toHaveLength(1);
    expect(canvas.querySelectorAll("path")).toHaveLength(2);
  });

  it("fades everything that is not a neighbour of the hovered node", () => {
    renderCanvas();

    fireEvent.mouseEnter(document.querySelector('[data-concept="agent-loop"]')!);

    expect(document.querySelector('[data-concept="tool-use"]')).not.toHaveAttribute("data-dim");
    expect(document.querySelector('[data-concept="planner"]')).not.toHaveAttribute("data-dim");
    fireEvent.mouseLeave(document.querySelector('[data-concept="agent-loop"]')!);

    fireEvent.mouseEnter(document.querySelector('[data-concept="planner"]')!);
    expect(document.querySelector('[data-concept="tool-use"]')).toHaveAttribute("data-dim", "true");
  });

  it("selects on click and on the keyboard", () => {
    const { onSelect } = renderCanvas();

    fireEvent.click(document.querySelector('[data-concept="tool-use"]')!);
    expect(onSelect).toHaveBeenCalledWith("tool-use");

    fireEvent.keyDown(document.querySelector('[data-concept="planner"]')!, { key: "Enter" });
    expect(onSelect).toHaveBeenCalledWith("planner");
  });

  it("zooms by widening the drawing instead of shrinking the labels", () => {
    renderCanvas();

    const svg = () => document.querySelector("svg[role='img']")!;
    const initial = Number(svg().getAttribute("width"));
    fireEvent.click(screen.getByRole("button", { name: copy.zoomIn }));
    expect(Number(svg().getAttribute("width"))).toBeGreaterThan(initial);

    fireEvent.click(screen.getByRole("button", { name: copy.zoomReset }));
    expect(Number(svg().getAttribute("width"))).toBe(initial);
  });

  it("paints the declared cluster colour on its band accent", () => {
    renderCanvas();

    const colours = [...document.querySelectorAll("rect")].map(node =>
      node.getAttribute("fill"),
    );
    expect(colours).toContain("#111111");
    expect(colours).toContain(CLUSTER_FALLBACK_COLORS[1]);
  });
});
