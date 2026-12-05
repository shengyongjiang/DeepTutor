import { fireEvent, render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ThemePackCard } from "@/components/settings/ThemePackCard";
import type { ThemePackMeta } from "@/lib/theme-packs";

const state = vi.hoisted(() => ({ language: "en" }));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: state.language } }),
}));

function pack(overrides: Partial<ThemePackMeta> = {}): ThemePackMeta {
  return {
    id: "academic-paper",
    name: { en: "Academic Paper", zh: "学术纸感" },
    version: "1.0.1",
    author: "DeepTutor",
    mode: "light",
    based_on: "light",
    preview: {
      background: "#f7f1e3",
      primary: "#1f4d78",
      foreground: "#241d16",
      card: "#fffdf7",
    },
    css_url: "/api/ext/themes/academic-paper/tokens.css",
    etag: "abc123",
    ...overrides,
  };
}

function renderCard(meta: ThemePackMeta = pack()) {
  const onSelect = vi.fn();
  const view = render(<ThemePackCard pack={meta} selected={false} onSelect={onSelect} />);
  return { ...view, onSelect };
}

beforeEach(() => {
  state.language = "en";
});

describe("ThemePackCard label", () => {
  it("names the pack in English when the interface is English", () => {
    const { container } = renderCard();

    const label = container.querySelector('[title="Academic Paper"]');
    expect(label?.textContent).toBe("Academic Paper");
    // The Chinese name is not repeated on a phone-width card.
    expect(container.textContent).not.toContain("学术纸感");
  });

  it("names the pack in Chinese when the interface is Chinese", () => {
    state.language = "zh-CN";
    const { container } = renderCard();

    const label = container.querySelector('[title="学术纸感"]');
    expect(label?.textContent).toBe("学术纸感");
    expect(container.textContent).not.toContain("Academic Paper");
  });

  it("falls back to the other language, then to the id", () => {
    const first = renderCard(pack({ name: { en: "", zh: "学术纸感" } }));
    expect(first.container.querySelector('[title="学术纸感"]')).not.toBeNull();
    first.unmount();

    const second = renderCard(pack({ name: { en: "", zh: "" } }));
    expect(second.container.querySelector('[title="academic-paper"]')).not.toBeNull();
  });

  it("keeps the label to one truncating line inside the grid cell", () => {
    const { container } = renderCard();

    const label = container.querySelector('[title="Academic Paper"]');
    expect(label).not.toBeNull();
    expect(label?.className).toContain("truncate");
    expect(label?.className).toContain("min-w-0");
    expect(container.querySelector("button")?.className).toContain("min-w-0");
  });

  it("still selects the pack when the label is tapped", () => {
    const { container, onSelect } = renderCard();

    fireEvent.click(container.querySelector("button")!);
    expect(onSelect).toHaveBeenCalledWith("academic-paper");
  });
});
