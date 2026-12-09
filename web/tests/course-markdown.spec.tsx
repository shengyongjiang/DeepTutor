import { describe, expect, it } from "vitest";

import { courseDocRoute, documentBody } from "@/extensions/course-map/components/CourseMarkdown";

/**
 * Links inside the export are relative files (`lectures/01.md`), because the
 * directory has to open in any Markdown tool. In the app they have to become
 * routes — and a link the app has no page for must not become a dead one.
 */
describe("courseDocRoute", () => {
  it("maps sibling lecture files through the current directory", () => {
    expect(courseDocRoute("01.md", "lectures/03.md")).toContain("/ext/course-map/lectures/1");
    expect(courseDocRoute("../index.md", "lectures/03.md")).toContain("/ext/course-map");
    expect(courseDocRoute("../concepts.md", "lectures/03.md")).toContain(
      "/ext/course-map/concepts",
    );
    expect(courseDocRoute("concepts.md", "index.md")).toContain("/ext/course-map/concepts");
  });

  it("keeps an in-page anchor", () => {
    expect(courseDocRoute("../index.md#模块总览", "lectures/03.md")).toContain("#模块总览");
  });

  it("leaves non-Markdown targets alone", () => {
    expect(courseDocRoute("https://example.test/paper.pdf", "index.md")).toBeNull();
    expect(courseDocRoute("https://web.stanford.edu/slides.pdf#page=4", "lectures/01.md")).toBeNull();
    expect(courseDocRoute("#本讲概览", "lectures/01.md")).toBeNull();
    expect(courseDocRoute("figures/loop.png", "lectures/01.md")).toBeNull();
  });

  it("does not invent a route for a file the app cannot render", () => {
    expect(courseDocRoute("notes/extra.md", "index.md")).toBeNull();
    expect(courseDocRoute("../../outside.md", "lectures/01.md")).toBeNull();
  });
});

describe("documentBody", () => {
  it("drops the frontmatter and only the first H1", () => {
    const text = '---\ntitle: "课程大纲"\nlectures: 19\n---\n\n# 课程大纲\n\n正文\n\n# 另一个标题\n';
    expect(documentBody(text)).toBe("正文\n\n# 另一个标题\n");
  });

  it("keeps a document without frontmatter", () => {
    expect(documentBody("> 引用\n\n# 标题\n")).toBe("> 引用\n\n# 标题\n");
  });

  it("does not treat a thematic break as frontmatter", () => {
    expect(documentBody("# 标题\n\n---\n\n正文\n")).toBe("---\n\n正文\n");
  });
});
