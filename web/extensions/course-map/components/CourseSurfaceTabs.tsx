"use client";

import Link from "next/link";
import { Network, Table2 } from "lucide-react";
import { scopedUrl } from "@/lib/workspace-scope";
import { fill, type CourseMapCopy } from "./copy";

/**
 * The two views of one course: its lecture map and its concept graph.
 *
 * They are one feature, not two pages, so the switch sits at the top of both
 * with the same weight — and carries each side's count, because "how many
 * concepts does this course actually have" is the reason to open the graph.
 */
export function CourseSurfaceTabs({
  active,
  lectures,
  concepts,
  copy,
}: {
  active: "map" | "concepts";
  lectures?: number;
  concepts?: number;
  copy: CourseMapCopy;
}) {
  const tabs = [
    {
      key: "map" as const,
      href: "/ext/course-map",
      icon: Table2,
      label: copy.courseMapTab,
      count: lectures,
    },
    {
      key: "concepts" as const,
      href: "/ext/course-map/concepts",
      icon: Network,
      label: copy.conceptGraph,
      count: concepts,
    },
  ];
  return (
    <div role="tablist" aria-label={copy.courseMap} className="mb-5 flex flex-wrap gap-1.5">
      {tabs.map(tab => {
        const current = tab.key === active;
        const Icon = tab.icon;
        return (
          <Link
            key={tab.key}
            href={scopedUrl(tab.href)}
            role="tab"
            aria-selected={current}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] transition-colors ${
              current
                ? "border-[var(--foreground)]/25 bg-[var(--foreground)] text-[var(--background)]"
                : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
            }`}
          >
            <Icon size={13} />
            {tab.label}
            {typeof tab.count === "number" ? (
              <span className={current ? "opacity-70" : "opacity-60"}>
                {fill(
                  tab.key === "map" ? copy.lectureCountTab : copy.conceptCountTab,
                  { count: tab.count },
                )}
              </span>
            ) : null}
          </Link>
        );
      })}
    </div>
  );
}
