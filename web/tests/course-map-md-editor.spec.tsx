import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  CourseMapRequestError,
  type CourseDocData,
} from "@/extensions/course-map/api";
import { CourseMarkdownEditor } from "@/extensions/course-map/components/CourseMarkdownEditor";
import { courseMapCopy } from "@/extensions/course-map/components/copy";

const mocks = vi.hoisted(() => ({
  saveCourseDoc: vi.fn(),
  setCourseDocLock: vi.fn(),
}));

vi.mock("@/extensions/course-map/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/extensions/course-map/api")>();
  return {
    ...actual,
    saveCourseDoc: mocks.saveCourseDoc,
    setCourseDocLock: mocks.setCourseDocLock,
  };
});

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }),
}));

const DOC: CourseDocData = {
  path: "index.md",
  content: "# Demo\n\nOriginal body",
  locked: false,
  mtime: 123.456,
  size: 21,
};

function renderEditor(overrides: Partial<CourseDocData> = {}) {
  const onDocChange = vi.fn();
  const result = render(
    <CourseMarkdownEditor doc={{ ...DOC, ...overrides }} onDocChange={onDocChange} />,
  );
  return { ...result, onDocChange };
}

beforeEach(() => {
  mocks.saveCourseDoc.mockReset();
  mocks.setCourseDocLock.mockReset();
  vi.spyOn(window, "confirm").mockReturnValue(true);
});

describe("CourseMarkdownEditor", () => {
  it("starts in preview and switches to an editable monospace source view", () => {
    const { container } = renderEditor();

    expect(screen.getByRole("button", { name: /Preview/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText("Original body")).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Source/ }));

    const editor = screen.getByRole("textbox", { name: "Markdown source" });
    expect(editor).toHaveValue(DOC.content);
    expect(editor.className).toContain("font-mono");
    expect(screen.getByRole("button", { name: /Save/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Cancel/ })).toBeInTheDocument();
    expect(container.querySelector("[role='toolbar']")).not.toBeNull();
  });

  it("does not enter source mode or show save controls for a locked file", async () => {
    mocks.setCourseDocLock.mockResolvedValue({
      path: "index.md",
      locked: false,
      locked_at: null,
      locked_by: null,
      mtime: 123.456,
      size: 21,
    });
    const { onDocChange } = renderEditor({ locked: true });

    expect(screen.getByText("Locked")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Source/ })).toBeDisabled();
    expect(screen.queryByRole("button", { name: /Save/ })).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();

    // Unlock needs one confirmation; a dismissed prompt changes nothing.
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    fireEvent.click(screen.getByRole("button", { name: /Unlock file/ }));
    expect(mocks.setCourseDocLock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: /Unlock file/ }));
    await waitFor(() => expect(mocks.setCourseDocLock).toHaveBeenCalledWith("index.md", false));
    expect(onDocChange).toHaveBeenCalledWith(expect.objectContaining({ locked: false }));
  });

  it("asks before throwing away unsaved edits when switching back to preview", () => {
    renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    const editor = screen.getByRole("textbox", { name: "Markdown source" });
    fireEvent.change(editor, { target: { value: "# Changed\n\nDraft body" } });

    vi.mocked(window.confirm).mockReturnValueOnce(false);
    fireEvent.click(screen.getByRole("button", { name: /Preview/ }));
    expect(screen.getByRole("textbox", { name: "Markdown source" })).toHaveValue(
      "# Changed\n\nDraft body",
    );

    fireEvent.click(screen.getByRole("button", { name: /Preview/ }));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.getByText("Original body")).toBeInTheDocument();
  });

  it("saves with the base mtime, shows a success notice, and keeps the saved text", async () => {
    mocks.saveCourseDoc.mockResolvedValue({
      path: "index.md",
      locked: false,
      mtime: 200,
      size: 17,
    });
    const onDocChange = vi.fn();
    const { rerender } = render(
      <CourseMarkdownEditor doc={DOC} onDocChange={onDocChange} />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    fireEvent.change(screen.getByRole("textbox", { name: "Markdown source" }), {
      target: { value: "# Saved\n\nNew body" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Save/ }));

    await waitFor(() =>
      expect(mocks.saveCourseDoc).toHaveBeenCalledWith("index.md", "# Saved\n\nNew body", 123.456),
    );
    expect(await screen.findByRole("status")).toHaveTextContent("Saved");
    expect(onDocChange).toHaveBeenCalledWith(
      expect.objectContaining({ content: "# Saved\n\nNew body", mtime: 200 }),
    );
    // The page feeds the saved document back in; the success notice survives.
    rerender(
      <CourseMarkdownEditor
        doc={{ ...DOC, content: "# Saved\n\nNew body", mtime: 200 }}
        onDocChange={onDocChange}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Saved");
    expect(screen.getByRole("textbox", { name: "Markdown source" })).toHaveValue(
      "# Saved\n\nNew body",
    );
  });

  it("saves on Cmd/Ctrl+S in source mode", async () => {
    mocks.saveCourseDoc.mockResolvedValue({
      path: "index.md",
      locked: false,
      mtime: 300,
      size: 4,
    });
    renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    fireEvent.change(screen.getByRole("textbox", { name: "Markdown source" }), {
      target: { value: "next" },
    });

    fireEvent.keyDown(window, { key: "s", metaKey: true });

    await waitFor(() => expect(mocks.saveCourseDoc).toHaveBeenCalledTimes(1));
  });

  it("shows a 409 conflict without losing the draft", async () => {
    mocks.saveCourseDoc.mockRejectedValue(
      new CourseMapRequestError("文件已被修改，请刷新", 409),
    );
    renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    const editor = screen.getByRole("textbox", { name: "Markdown source" });
    fireEvent.change(editor, { target: { value: "# My unsaved work" } });

    fireEvent.click(screen.getByRole("button", { name: /Save/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/changed elsewhere/i);
    expect(editor).toHaveValue("# My unsaved work");
  });

  it("shows a network error without losing the draft", async () => {
    mocks.saveCourseDoc.mockRejectedValue(new Error("Network unavailable"));
    renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    const editor = screen.getByRole("textbox", { name: "Markdown source" });
    fireEvent.change(editor, { target: { value: "# Offline edit" } });

    fireEvent.click(screen.getByRole("button", { name: /Save/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Network unavailable");
    expect(editor).toHaveValue("# Offline edit");
  });

  it("intercepts beforeunload and internal link clicks while the draft is dirty", () => {
    const { container } = renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));
    fireEvent.change(screen.getByRole("textbox", { name: "Markdown source" }), {
      target: { value: "dirty" },
    });

    const unload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(unload);
    expect(unload.defaultPrevented).toBe(true);

    const link = document.createElement("a");
    link.href = "/somewhere-else";
    link.textContent = "leave";
    container.appendChild(link);
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    link.dispatchEvent(click);
    expect(click.defaultPrevented).toBe(true);
  });

  it("wraps the toolbar and keeps the source editor inside a 390px viewport", () => {
    const { container } = renderEditor();
    fireEvent.click(screen.getByRole("button", { name: /Source/ }));

    const card = container.querySelector("section");
    expect(card?.className).toContain("min-w-0");
    expect(card?.className).toContain("max-w-full");
    const toolbar = screen.getByRole("toolbar");
    expect(toolbar.className).toContain("flex-wrap");
    expect(toolbar.className).toContain("max-w-full");
    const editor = screen.getByRole("textbox", { name: "Markdown source" });
    expect(editor.className).toContain("w-full");
    expect(editor.className).toContain("min-w-0");
    expect(editor.className).toContain("max-w-full");
  });

  it("keeps both zh and en copy for the new toolbar controls", () => {
    const en = courseMapCopy("en");
    const zh = courseMapCopy("zh");
    expect(en.mdSource).toBe("Source");
    expect(zh.mdSource).toBe("源代码");
    expect(zh.mdPreview).toBe("预览");
    expect(zh.lockFile).toBeTruthy();
    expect(zh.unlockFile).toBeTruthy();
  });
});
