import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ConceptGraphOverview } from "@/extensions/course-map/api";
import { ConceptGraphPage } from "@/extensions/course-map/components/ConceptGraphPage";

const state = vi.hoisted(() => ({
  search: "",
  push: vi.fn(),
  replace: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: state.push, replace: state.replace }),
  usePathname: () => "/ext/course-map/concepts",
  useSearchParams: () => new URLSearchParams(state.search),
}));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "zh" } }),
}));

const graph = vi.hoisted(() => ({ current: {} as ConceptGraphOverview }));

vi.mock("@/extensions/course-map/api", () => ({
  fetchConceptGraph: async () => graph.current,
  patchConceptProgress: async (conceptId: string, level: number) => ({
    concept: { ...graph.current.concepts.find(row => row.id === conceptId)!, level },
    progress: { level, updated_at: "2026-01-01T00:00:00+00:00" },
    stats: { ...graph.current.stats, levels: [1, 0, 1, 1] },
  }),
  lectureSlidesPdfUrl: (lecture: number) => `/api/course-map/lectures/${lecture}/pdf`,
  readingMaterialRoute: (collection: string, material: string, page?: number) =>
    collection && material
      ? `/learning/reading/${collection}?material=${material}${page ? `&page=${page}` : ""}`
      : "",
}));

function concept(
  id: string,
  zh: string,
  overrides: Partial<ConceptGraphOverview["concepts"][number]> = {},
) {
  return {
    id,
    zh,
    en: `${id}-en`,
    cluster: "base",
    cluster_zh: "基础",
    lecture: 1,
    lecture_title: "课程概览",
    lecture_status: "new" as const,
    mastery_topic_id: "topic_demo_1",
    reading_workspace_id: "rw_demo",
    reading_material_id: "material_demo",
    has_raw_pdf: true,
    pages: [7],
    definition: "观察 → 决定 → 调用工具 → 拿到结果。",
    why: "后面每一讲都在补它的某一段。",
    pre: [],
    vs: ["tool-use"],
    level: 0 as const,
    ...overrides,
  };
}

beforeEach(() => {
  state.search = "";
  state.push.mockClear();
  state.replace.mockClear();
  window.sessionStorage.clear();
  graph.current = {
    configured: true,
    course: {
      slug: "demo",
      name: "DEMO 101",
      title: "Agents",
      semester: "Fall 2026",
      updated_at: "",
      course_url: "",
    },
    clusters: [
      { id: "base", zh: "基础", en: "Foundations", color: "#6ea8fe", order: 0 },
      { id: "cap", zh: "能力", en: "Capabilities", color: "", order: 1 },
    ],
    concepts: [
      concept("agent-loop", "智能体循环"),
      concept("tool-use", "工具调用", { cluster: "cap", lecture: 2, level: 2 }),
      concept("planner", "规划", { cluster: "cap", lecture: 3, lecture_status: "blocked" }),
    ],
    edges: [
      { source: "agent-loop", target: "tool-use", kind: "pre" },
      { source: "agent-loop", target: "tool-use", kind: "vs" },
    ],
    stats: { total: 3, levels: [2, 0, 1, 0], pre_edges: 1, vs_edges: 1 },
  };
});

describe("concept graph page", () => {
  it("counts each mastery level and filters the graph by the one clicked", async () => {
    render(<ConceptGraphPage />);

    const weak = await screen.findByRole("button", { name: /未学 2/ });
    expect(screen.getByRole("button", { name: /能讲 1/ })).toBeInTheDocument();
    expect(document.querySelectorAll("[data-concept]")).toHaveLength(3);

    fireEvent.click(weak);
    await waitFor(() => expect(document.querySelectorAll("[data-concept]")).toHaveLength(2));
    expect(document.querySelector('[data-concept="tool-use"]')).toBeNull();
  });

  it("switches to the table view and back", async () => {
    render(<ConceptGraphPage />);
    await screen.findByRole("button", { name: /未学 2/ });

    fireEvent.click(screen.getByRole("button", { name: /表格列表/ }));
    expect(screen.getAllByRole("row")).toHaveLength(4);

    fireEvent.click(screen.getByRole("button", { name: /图谱视图/ }));
    await waitFor(() => expect(document.querySelectorAll("[data-concept]")).toHaveLength(3));
  });

  it("opens the concept named by the URL and links its pages into Immersive Reading", async () => {
    state.search = "focus=agent-loop";

    render(<ConceptGraphPage />);

    expect(await screen.findByText("观察 → 决定 → 调用工具 → 拿到结果。")).toBeInTheDocument();
    const page = screen.getByRole("link", { name: "在沉浸阅读中打开 · p.7" });
    expect(page).toHaveAttribute(
      "href",
      "/learning/reading/rw_demo?material=material_demo&page=7",
    );
    // The original PDF stays one click away beside the Reading link.
    expect(screen.getByRole("link", { name: "原始 PDF · p.7" })).toHaveAttribute(
      "href",
      "/api/course-map/lectures/1/pdf#page=7",
    );
    expect(screen.getByRole("link", { name: "L01" }).getAttribute("href")).toContain(
      "/ext/course-map/lectures/1",
    );
  });

  it("saves a mastery level immediately and re-counts the KPIs", async () => {
    state.search = "focus=agent-loop";

    render(<ConceptGraphPage />);
    await screen.findByText("观察 → 决定 → 调用工具 → 拿到结果。");

    fireEvent.click(screen.getByRole("button", { name: "能用" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: /能用 1/ })).toBeInTheDocument(),
    );
  });

  it("hands a concept to the chat composer, prefilled, instead of sending it", async () => {
    state.search = "focus=agent-loop";

    render(<ConceptGraphPage />);
    await screen.findByText("观察 → 决定 → 调用工具 → 拿到结果。");

    fireEvent.click(screen.getByRole("button", { name: /AI 对比/ }));

    const pending = window.sessionStorage.getItem("deeptutor.pendingPrompt");
    expect(pending).toContain("智能体循环（agent-loop-en）");
    expect(pending).toContain("工具调用（tool-use-en）");
    expect(pending).toContain("核心区别");
    expect(state.push).toHaveBeenCalledWith("/chat?dt_workspace=");
  });

  it("prefills an explanation request from the concept itself", async () => {
    state.search = "focus=agent-loop";

    render(<ConceptGraphPage />);
    await screen.findByText("观察 → 决定 → 调用工具 → 拿到结果。");

    fireEvent.click(screen.getByRole("button", { name: /让 AI 讲解/ }));

    expect(window.sessionStorage.getItem("deeptutor.pendingPrompt")).toContain(
      "请结合当前课程知识库，讲解概念「智能体循环（agent-loop-en）」",
    );
  });

  it("says so when the course has no concept graph yet", async () => {
    graph.current = { configured: false } as never;

    render(<ConceptGraphPage />);

    expect(await screen.findByText("这门课还没有概念图谱数据。")).toBeInTheDocument();
  });
});
