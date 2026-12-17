import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { CourseMapOverview, LectureHub } from "@/extensions/course-map/api";
import { CourseMapPage } from "@/extensions/course-map/components/CourseMapPage";
import { LectureHubPage } from "@/extensions/course-map/components/LectureHubPage";

/**
 * The two course pages are shells around `courses/md/*.md`.
 *
 * Two properties are worth guarding, because both regress silently: the
 * Markdown is the only place the outline and a lecture's content come from
 * (the pages must not grow a second copy back), and long unbreakable text from
 * a LaTeX deck title must not push a 390px phone into horizontal scroll.
 */

const LONG_TITLE = "OOppeennHHaannddssOOnnMMoonnooppoolliieessAAnnddTThheeIInnvviissiibblleeHHaanndd";
const DECK_HREF = "/api/course-map/lectures/3/pdf";

const state = vi.hoisted(() => ({
  hub: null as unknown as LectureHub,
  course: null as unknown as CourseMapOverview,
  doc: "",
  requested: [] as string[],
}));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }),
}));

vi.mock("@/extensions/course-map/api", () => ({
  fetchCourseMap: async () => state.course,
  fetchLectureHub: async () => state.hub,
  fetchCourseDoc: async (path: string) => {
    state.requested.push(path);
    return state.doc;
  },
  fetchCourseDocData: async (path: string) => {
    state.requested.push(path);
    return {
      path,
      content: state.doc,
      locked: false,
      mtime: 100,
      size: state.doc.length,
    };
  },
  saveCourseDoc: async () => ({ path: "index.md", locked: false, mtime: 101, size: 1 }),
  setCourseDocLock: async (path: string, locked: boolean) => ({
    path,
    locked,
    locked_at: locked ? "2026-12-17T00:00:00+00:00" : null,
    locked_by: locked ? "user" : null,
    mtime: 100,
    size: 1,
  }),
  lectureDocPath: (lecture: number) => `lectures/${String(lecture).padStart(2, "0")}.md`,
  patchLectureProgress: async () => ({ lecture: 3, progress: state.hub.progress }),
  patchPaperProgress: async () => ({ progress: { status: "read", rating: 0 } }),
  lectureSlidesPdfUrl: (lecture: number) => `/api/course-map/lectures/${lecture}/pdf`,
  readingMaterialRoute: (collection: string, material: string, page?: number) =>
    collection && material
      ? `/learning/reading/${collection}?material=${material}${page ? `&page=${page}` : ""}`
      : "",
}));

function hub(): LectureHub {
  return {
    configured: true,
    course: {
      slug: "agentic",
      name: "Agentic AI",
      title: "Agentic AI",
      semester: "2026",
      updated_at: "2026-01-01T00:00:00+00:00",
      course_url: "",
    },
    lecture: {
      n: 3,
      title: "Open Hands",
      zh: "开放式工具调用",
      module: "Module 1",
      date: "2026-01-02",
      videos: {
        youtube: "",
        zh: {
          url: "https://cdn.test/zh.mp4",
          label: "中文配音",
          seconds: 3725,
          title: "L03 中文配音",
        },
        en: null,
      },
      slides: {
        label: "Slides",
        pages: 39,
        path: "slides.pdf",
        url: "",
        reading_workspace_id: "",
        reading_material_id: "",
        outline: [{ p: 1, section: "Opening", title: "课程概览" }],
      },
      readings: [
        {
          id: "paper-1",
          label: "ReAct",
          type: "pdf",
          required: true,
          pages: 12,
          url: "",
          path: "",
          reading_workspace_id: "rw_1",
          reading_material_id: "mat_1",
          note: "",
          paper_status: "unread",
          rating: 0,
          paper_updated_at: "",
        },
      ],
      concepts: [
        {
          id: "agent-loop",
          name: "Agent Loop",
          zh: "智能体循环",
          definition: "",
          page: 3,
          pages: [3],
          cluster: "base",
          cluster_zh: "基础",
          why: "",
          pre: [],
          vs: [],
        },
      ],
      checks: [{ id: "check-1", label: "跑通最小 demo", done: false }],
      mastery_topic_id: "",
      practice_category_id: null,
      quiz_count: 0,
      notebook_id: "",
    },
    progress: {
      status: "doing",
      watched: false,
      slides: false,
      notes: false,
      updated_at: "2026-01-01T00:00:00+00:00",
    },
    navigation: { total: 10, previous: 2, next: 4 },
  };
}

function overview(): CourseMapOverview {
  return {
    configured: true,
    course: {
      slug: "agentic",
      name: "Agentic AI",
      title: "Agentic AI",
      semester: "2026",
      updated_at: "2026-01-01T00:00:00+00:00",
      course_url: "",
    },
    stats: { lectures: 3, slide_pages: 69, papers: 1, quiz: 3, concepts: 2 },
    progress: {
      total: 3,
      new: 2,
      doing: 1,
      done: 0,
      blocked: 0,
      watched: 0,
      slides: 0,
      notes: 0,
      percent: 0,
    },
    papers: { unread: 1, read: 0, reread: 0, skip: 0, rated: 0 },
    modules: [],
    lectures: [],
  };
}

const LECTURE_DOC = [
  "# L03 · 开放式工具调用",
  "",
  "| 项目 | 内容 |",
  "|---|---|",
  "| 幻灯片 | 39 页 |",
  "",
  "## 幻灯片",
  "",
  "**Slides** · 39 页",
  "",
  "- [在线打开 / 下载 PDF](https://cdn.test/deck.pdf)",
  // A LaTeX deck's filename is the unbreakable, over-long text left in the
  // lecture file now that per-page titles are gone.
  `- 本地文件：\`${LONG_TITLE}.pdf\``,
  "",
  "## 学习检查",
  "",
  "- [ ] 跑通最小 demo",
].join("\n");

const OUTLINE_DOC = [
  "# Agentic AI",
  "",
  "## 课程大纲",
  "",
  "| # | 讲次 | 日期 |",
  "|---|---|---|",
  "| 1 | [课程概览](lectures/01.md) | 2026-01-01 |",
  "",
  "完整概念表见 [concepts.md](concepts.md)。",
].join("\n");

function classes(element: Element | null): string {
  return element?.getAttribute("class") ?? "";
}

beforeEach(() => {
  state.hub = hub();
  state.course = overview();
  state.doc = LECTURE_DOC;
  state.requested = [];
});

describe("LectureHubPage around the Markdown", () => {
  it("asks the API for this lecture's file and renders it", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);

    // The list item's own text is " — <title>", so match on the title itself.
    expect(await screen.findByText(new RegExp(LONG_TITLE))).toBeInTheDocument();
    expect(state.requested).toContain("lectures/03.md");
    // The page header owns the title; the Markdown's own H1 is dropped.
    expect(container.querySelector("[dir='auto'] h1")).toBeNull();
    expect(screen.getByRole("heading", { level: 2, name: "幻灯片" })).toBeInTheDocument();
  });

  it("keeps long deck titles and wide tables inside a phone viewport", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);
    const title = await screen.findByText(new RegExp(LONG_TITLE));

    const prose = container.querySelector("[dir='auto']");
    expect(classes(prose)).toContain("min-w-0");
    expect(classes(prose)).toContain("break-words");
    expect(classes(title.closest("li"))).toContain("min-w-0");
    // An implicit single track is sized to max-content, so the two columns have
    // to be allowed to shrink, exactly as on the mobile-layout fix.
    const columns = Array.from(container.querySelectorAll("div.space-y-5"));
    expect(columns).toHaveLength(2);
    expect(classes(columns[0].parentElement)).toContain("grid-cols-1");
    for (const column of columns) expect(classes(column)).toContain("min-w-0");
    const table = container.querySelector("table");
    expect(table).not.toBeNull();
    expect(classes(table!.parentElement)).toContain("overflow-x-auto");
    expect(classes(table!.parentElement)).toContain("min-w-0");
  });

  it("links the original PDF without an embed toggle or iframe", async () => {
    render(<LectureHubPage lecture={3} />);
    await screen.findByText(new RegExp(LONG_TITLE));

    expect(document.querySelector(`a[href="${DECK_HREF}"]`)).not.toBeNull();
    expect(screen.queryByRole("button", { name: /Embed the PDF/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Hide the PDF/ })).toBeNull();
    expect(document.querySelector("iframe")).toBeNull();
  });

  it("opens the deck's own reading material beside the chat when it exists", async () => {
    state.hub.lecture.slides.reading_workspace_id = "rw_deck";
    state.hub.lecture.slides.reading_material_id = "mat_deck";
    render(<LectureHubPage lecture={3} />);
    await screen.findByText(new RegExp(LONG_TITLE));

    const link = document.querySelector('a[href="/learning/reading/rw_deck?material=mat_deck"]');
    expect(link).not.toBeNull();
    expect(link).toHaveTextContent("Open in Immersive Reading");
    // It belongs to the slide card, next to the PDF it opens beside the chat.
    expect(link!.closest("section")).toHaveTextContent(/Slides/);
    // In-app route: the reading companion replaces the page, not a new tab.
    expect(link).not.toHaveAttribute("target");
    // The raw PDF link stays; there is no embed toggle.
    expect(document.querySelector(`a[href="${DECK_HREF}"]`)).not.toBeNull();
    expect(screen.queryByRole("button", { name: /Embed the PDF/ })).toBeNull();
  });

  it("draws no reading button for a deck that was never imported", async () => {
    render(<LectureHubPage lecture={3} />);
    await screen.findByText(new RegExp(LONG_TITLE));

    const slidesCard = screen.getByRole("heading", { name: /Slides/ }).closest("section");
    expect(slidesCard).not.toBeNull();
    expect(slidesCard!.querySelector('a[href^="/learning/reading/"]')).toBeNull();
    expect(screen.queryByText("Open in Immersive Reading")).toBeNull();
    expect(document.querySelector(`a[href="${DECK_HREF}"]`)).not.toBeNull();
  });

  it("keeps the learner's controls in the shell without the checklist card", async () => {
    render(<LectureHubPage lecture={3} />);
    await screen.findByText(new RegExp(LONG_TITLE));

    // Status, reading progress and the native loop are state, not content.
    expect(screen.getByRole("button", { name: "In progress" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText("Reading progress")).toBeInTheDocument();
    expect(screen.getByText("ReAct")).toBeInTheDocument();
    expect(screen.getByText("DeepTutor study loop")).toBeInTheDocument();
    // The Markdown owns the checklist; the page must not draw a second one.
    expect(screen.queryByText("This lecture's checklist")).toBeNull();
    expect(screen.queryByRole("button", { name: /Went through the slides/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Watched the video/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Wrote notes/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Mark as watched/ })).toBeNull();
  });

  it("explains a course that was imported but never exported", async () => {
    state.doc = "";
    render(<LectureHubPage lecture={3} />);

    expect(
      await screen.findByText("This course has not been exported to Markdown yet."),
    ).toBeInTheDocument();
  });
});

describe("CourseMapPage around the Markdown", () => {
  it("renders the exported outline and maps its file links onto routes", async () => {
    state.doc = OUTLINE_DOC;
    render(<CourseMapPage />);

    const lecture = await screen.findByRole("link", { name: "课程概览" });
    expect(lecture.getAttribute("href")).toContain("/ext/course-map/lectures/1");
    expect(screen.getByRole("link", { name: "concepts.md" }).getAttribute("href")).toContain(
      "/ext/course-map/concepts",
    );
    expect(state.requested).toEqual(["index.md"]);
    // The KPI panel is the shell's own; the outline below it is the file.
    expect(screen.getByText("Slide pages")).toBeInTheDocument();
  });

  it("offers the export command instead of failing when there is no file", async () => {
    state.doc = "";
    render(<CourseMapPage />);

    expect(
      await screen.findByText("This course has not been exported to Markdown yet."),
    ).toBeInTheDocument();
  });
});
