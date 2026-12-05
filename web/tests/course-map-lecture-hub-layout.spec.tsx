import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { LectureHub } from "@/extensions/course-map/api";
import { LectureHubPage } from "@/extensions/course-map/components/LectureHubPage";

/** Slide titles are copied from a LaTeX deck, so they can arrive as one
 *  unbreakable run of characters — the case that used to push the hub wider
 *  than a 390px phone screen. */
const LONG_TITLE = "OOppeennHHaannddssOOnnMMoonnooppoolliieessAAnnddTThheeIInnvviissiibblleeHHaanndd";
const DECK_HREF = "/api/course-map/lectures/3/pdf";

const state = vi.hoisted(() => ({ hub: null as unknown as LectureHub }));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }),
}));

vi.mock("@/extensions/course-map/api", () => ({
  fetchLectureHub: async () => state.hub,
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
          title: "L03 中文配音：开放式工具调用与多轮任务规划 完整版录音",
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
        outline: [
          { p: 1, section: "Opening", title: "课程概览" },
          { p: 2, section: "Opening", title: LONG_TITLE },
        ],
      },
      readings: [],
      concepts: [],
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

function classes(element: Element | null): string {
  return element?.getAttribute("class") ?? "";
}

beforeEach(() => {
  state.hub = hub();
});

describe("LectureHubPage mobile layout guards", () => {
  it("lets the two-column grid shrink to the viewport", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);
    await screen.findByText(LONG_TITLE);

    const columns = Array.from(container.querySelectorAll("div.space-y-5"));
    expect(columns).toHaveLength(2);
    // An implicit single track is sized to max-content, so a long outline title
    // used to widen the whole page (556px on a 390px screen).
    expect(classes(columns[0].parentElement)).toContain("grid-cols-1");
    for (const column of columns) {
      expect(classes(column)).toContain("min-w-0");
    }
  });

  it("keeps a video row's label, title and duration inside the card", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);
    await screen.findByText(LONG_TITLE);

    const row = container.querySelector('a[href="https://cdn.test/zh.mp4"]');
    expect(row).not.toBeNull();
    expect(classes(row)).toContain("min-w-0");
    expect(classes(row)).toContain("flex-wrap");
    // The label can never eat more than a slice of the row, and the title truncates.
    const label = row!.querySelector("span");
    expect(classes(label)).toContain("truncate");
    expect(classes(label)).toContain("max-w-[45%]");
    expect(classes(row!.querySelector("span.min-w-0"))).toContain("truncate");
  });

  it("wraps the slides header actions instead of clipping the deck link", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);
    await screen.findByText(LONG_TITLE);

    const deckLink = container.querySelector(`a[href="${DECK_HREF}"]`);
    expect(deckLink).not.toBeNull();
    const action = deckLink!.parentElement;
    expect(classes(action)).toContain("flex-wrap");
    expect(classes(action)).toContain("max-w-full");
  });

  it("wraps an unbreakable outline title instead of overflowing it", async () => {
    const { container } = render(<LectureHubPage lecture={3} />);
    const outlineLink = await screen.findByText(LONG_TITLE);

    expect(classes(outlineLink)).toContain("break-words");
    expect(classes(outlineLink)).toContain("min-w-0");
    expect(classes(outlineLink.closest("li"))).toContain("min-w-0");
  });
});
