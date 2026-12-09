"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import "katex/dist/katex.min.css";

import { scopedUrl } from "@/lib/workspace-scope";

/**
 * The course's own Markdown, rendered as the page body.
 *
 * `scripts/course_md_export.py` writes `index.md`, `lectures/NN.md` and
 * `concepts.md`; the pages only supply the chrome around them. Two things have
 * to hold here:
 *
 * * the export is portable, so links inside it are relative files. A `.md`
 *   link is mapped back onto this extension's routes; everything else (the
 *   original PDF, YouTube, arXiv) opens as the file says.
 * * a phone must not scroll sideways: wrappers are `min-w-0`, prose breaks
 *   words, and a wide table scrolls inside its own box.
 */

/** Resolve `href` against the document at `from`, then onto an app route. */
export function courseDocRoute(href: string, from: string): string | null {
  const cut = href.indexOf("#");
  const target = cut === -1 ? href : href.slice(0, cut);
  const hash = cut === -1 ? "" : href.slice(cut);
  if (!target.endsWith(".md")) return null;
  const base = from.includes("/") ? from.slice(0, from.lastIndexOf("/")) : "";
  const parts = [...(base ? base.split("/") : []), ...target.split("/")];
  const resolved: string[] = [];
  for (const part of parts) {
    if (!part || part === ".") continue;
    if (part === "..") {
      resolved.pop();
      continue;
    }
    resolved.push(part);
  }
  const doc = resolved.join("/").replace(/\.md$/, "");
  if (doc === "index") return scopedUrl("/ext/course-map") + hash;
  if (doc === "concepts") return scopedUrl("/ext/course-map/concepts") + hash;
  const lecture = /^lectures\/(\d+)$/.exec(doc);
  if (lecture) return scopedUrl(`/ext/course-map/lectures/${Number(lecture[1])}`) + hash;
  return null;
}

const FRONTMATTER = /^---\r?\n[\s\S]*?\r?\n---(?:\r?\n)+/;
const FIRST_TITLE = /^#\s+.*(?:\r?\n)+/;

/**
 * The document's body: no YAML frontmatter and no H1.
 *
 * The frontmatter is metadata for other tools (counters, slug, semester) and
 * the page header already shows the title, so rendering either would print the
 * same facts twice — or, for `---`, print the block as prose.
 */
export function documentBody(content: string): string {
  return content.replace(FRONTMATTER, "").replace(FIRST_TITLE, "");
}

const LINK_CLASS = "text-[var(--primary)] underline decoration-[var(--primary)]/30 underline-offset-2 hover:decoration-[var(--primary)]";

function Anchor({ href, children }: { href?: string; children?: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer noopener" className={LINK_CLASS}>
      {children}
    </a>
  );
}

export function CourseMarkdown({
  content,
  path,
  className = "",
}: {
  content: string;
  /** The document's path inside the export, so relative links resolve. */
  path: string;
  className?: string;
}) {
  return (
    <div
      dir="auto"
      className={`min-w-0 max-w-full break-words text-[13.5px] leading-relaxed text-[var(--foreground)] ${className}`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          h1: ({ node: _node, ...props }: any) => (
            <h1 className="mb-3 mt-6 text-[19px] font-semibold" {...props} />
          ),
          h2: ({ node: _node, ...props }: any) => (
            <h2
              className="mb-3 mt-7 border-b border-[var(--border)] pb-1.5 text-[15px] font-semibold"
              {...props}
            />
          ),
          h3: ({ node: _node, ...props }: any) => (
            <h3 className="mb-2 mt-5 text-[14px] font-semibold" {...props} />
          ),
          h4: ({ node: _node, ...props }: any) => (
            <h4 className="mb-1.5 mt-4 text-[12.5px] font-semibold uppercase tracking-wide text-[var(--muted-foreground)]" {...props} />
          ),
          p: ({ node: _node, ...props }: any) => <p className="my-2" {...props} />,
          strong: ({ node: _node, ...props }: any) => (
            <strong className="font-semibold" {...props} />
          ),
          ul: ({ node: _node, ...props }: any) => (
            <ul className="my-2 list-disc space-y-1 pl-5" {...props} />
          ),
          ol: ({ node: _node, ...props }: any) => (
            <ol className="my-2 list-decimal space-y-1 pl-5" {...props} />
          ),
          li: ({ node: _node, ...props }: any) => (
            <li className="min-w-0 [&>p]:my-0" {...props} />
          ),
          blockquote: ({ node: _node, ...props }: any) => (
            <blockquote
              className="my-3 border-l-2 border-[var(--border)] pl-3 text-[var(--muted-foreground)] [&>p]:my-1"
              {...props}
            />
          ),
          hr: ({ node: _node }: any) => <hr className="my-5 border-[var(--border)]" />,
          code: ({ node: _node, ...props }: any) => (
            <code
              className="rounded bg-[var(--muted)] px-1 py-0.5 font-mono text-[0.9em]"
              {...props}
            />
          ),
          pre: ({ node: _node, ...props }: any) => (
            <pre
              className="my-3 min-w-0 overflow-x-auto rounded-lg border border-[var(--border)] bg-[var(--muted)]/50 p-3 text-[12px]"
              {...props}
            />
          ),
          // GFM task list items: the checkbox is content, not a control.
          input: ({ node: _node, ...props }: any) => (
            <input className="mr-1.5 align-middle accent-[var(--primary)]" {...props} />
          ),
          table: ({ node: _node, ...props }: any) => (
            <div className="my-3 min-w-0 max-w-full overflow-x-auto rounded-lg border border-[var(--border)]">
              <table className="min-w-full border-collapse text-[12.5px]" {...props} />
            </div>
          ),
          thead: ({ node: _node, ...props }: any) => (
            <thead className="bg-[var(--muted)]/60 text-left" {...props} />
          ),
          th: ({ node: _node, ...props }: any) => (
            <th
              className="whitespace-nowrap border-b border-[var(--border)] px-2.5 py-1.5 font-medium"
              {...props}
            />
          ),
          td: ({ node: _node, ...props }: any) => (
            <td
              className="border-b border-[var(--border)]/60 px-2.5 py-1.5 align-top break-words"
              {...props}
            />
          ),
          a: ({ node: _node, href, children }: any) => {
            if (!href) return <span>{children}</span>;
            if (href.startsWith("#")) {
              return (
                <a href={href} className={LINK_CLASS}>
                  {children}
                </a>
              );
            }
            const route = courseDocRoute(String(href), path);
            if (route) {
              return (
                <Link href={route} className={LINK_CLASS}>
                  {children}
                </Link>
              );
            }
            if (/^(https?:|mailto:)/i.test(String(href))) {
              return <Anchor href={String(href)}>{children}</Anchor>;
            }
            // A relative file the app does not serve (a figure, say) stays a
            // plain link so the browser can still resolve it.
            return <Anchor href={String(href)}>{children}</Anchor>;
          },
        }}
      >
        {documentBody(content)}
      </ReactMarkdown>
    </div>
  );
}
