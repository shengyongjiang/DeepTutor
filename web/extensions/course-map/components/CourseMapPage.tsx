"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useTranslation } from "react-i18next";
import { ArrowLeft, AlertCircle, RefreshCw } from "lucide-react";
import {
  FeaturePage,
  PAGE_SECTION_TITLE_CLASS,
  PageHeader,
} from "@/components/layout/FeaturePage";
import { scopedUrl } from "@/lib/workspace-scope";
import {
  fetchCourseMap,
  type CourseLectureSummary,
  type CourseMapOverview,
  type CourseModule,
  type LectureStatus,
} from "@/extensions/course-map/api";
import { CourseSurfaceTabs } from "./CourseSurfaceTabs";
import { courseMapCopy, fill } from "./copy";
import { BADGE_ICONS, Badge, ProgressBar, StatusPill } from "./ui";

type Filter = "all" | "slides" | "active" | "done" | "new";

const FILTER_ORDER: Filter[] = ["all", "slides", "active", "done", "new"];

function matches(row: CourseLectureSummary, filter: Filter): boolean {
  switch (filter) {
    case "slides":
      return row.has_slides || row.slide_pages > 0;
    case "active":
      return row.status === "doing" || row.status === "blocked";
    case "done":
      return row.status === "done";
    case "new":
      return row.status === "new";
    default:
      return true;
  }
}

function lectureHref(lecture: number): string {
  return scopedUrl(`/ext/course-map/lectures/${lecture}`);
}

export function CourseMapPage() {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const [course, setCourse] = useState<CourseMapOverview | null>(null);
  const [unconfigured, setUnconfigured] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<Filter>("all");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    void fetchCourseMap()
      .then((body) => {
        if (!active) return;
        if (body.configured) {
          setCourse(body);
          setUnconfigured(false);
        } else {
          setCourse(null);
          setUnconfigured(true);
        }
        setError("");
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setError(caught instanceof Error ? caught.message : copy.loadFailed);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // `copy.loadFailed` is a fallback string, not a dependency.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revision]);

  const retry = useCallback(() => setRevision((value) => value + 1), []);

  /** Modules in course order, then any lecture the modules forgot. */
  const groups = useMemo(() => {
    if (!course) return [];
    const byNumber = new Map(course.lectures.map((row) => [row.n, row]));
    const placed = new Set<number>();
    const out: { id: string; name: string; nameEn: string; rows: CourseLectureSummary[] }[] = [];
    const push = (module: CourseModule) => {
      const rows: CourseLectureSummary[] = [];
      for (const number of module.lectures) {
        const row = byNumber.get(number);
        if (!row) continue;
        placed.add(number);
        if (matches(row, filter)) rows.push(row);
      }
      if (rows.length) out.push({ id: module.id, name: module.name, nameEn: module.name_en, rows });
    };
    course.modules.forEach(push);
    const rest = course.lectures.filter((row) => !placed.has(row.n) && matches(row, filter));
    if (rest.length) {
      out.push({ id: "rest", name: copy.otherModule, nameEn: "", rows: rest });
    }
    return out;
  }, [copy.otherModule, course, filter]);

  if (loading && !course) {
    return (
      <FeaturePage>
        <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">{copy.loading}</p>
      </FeaturePage>
    );
  }

  if (error && !course) {
    return (
      <FeaturePage>
        <div className="my-10 flex flex-col items-center gap-3 rounded-xl border border-dashed border-[var(--border)] px-6 py-12 text-center">
          <AlertCircle className="text-[var(--destructive)]" size={20} />
          <p className="text-sm text-[var(--foreground)]">{copy.loadFailed}</p>
          <p className="max-w-md text-xs text-[var(--muted-foreground)]">{error}</p>
          <button
            type="button"
            onClick={retry}
            className="mt-1 inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs hover:bg-[var(--muted)]"
          >
            <RefreshCw size={13} /> {copy.retry}
          </button>
        </div>
      </FeaturePage>
    );
  }

  if (unconfigured || !course) {
    return (
      <FeaturePage>
        <Link
          href={scopedUrl("/learning")}
          className="mb-5 inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <ArrowLeft size={14} /> {copy.backToLearning}
        </Link>
        <PageHeader title={copy.courseMap} description={copy.subtitle} />
        <div className="rounded-xl border border-dashed border-[var(--border)] px-6 py-12 text-center">
          <p className="text-sm text-[var(--foreground)]">{copy.unconfigured}</p>
          <p className="mt-2 text-xs text-[var(--muted-foreground)]">{copy.unconfiguredHint}</p>
        </div>
      </FeaturePage>
    );
  }

  const { course: identity, stats, progress, papers } = course;
  const statusLabel = (status: LectureStatus) => copy.status[status];

  return (
    <FeaturePage>
      <Link
        href={scopedUrl("/learning")}
        className="mb-5 inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
      >
        <ArrowLeft size={14} /> {copy.backToLearning}
      </Link>

      <PageHeader
        title={copy.courseMap}
        description={identity.title ? `${identity.name} · ${identity.title}` : identity.name}
        meta={
          identity.semester ? (
            <span className="text-xs text-[var(--muted-foreground)]">{identity.semester}</span>
          ) : null
        }
        action={
          identity.course_url ? (
            <a
              href={identity.course_url}
              target="_blank"
              rel="noreferrer noopener"
              className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--foreground)] hover:bg-[var(--muted)]"
            >
              {identity.name} ↗
            </a>
          ) : null
        }
      />

      <CourseSurfaceTabs
        active="map"
        lectures={stats.lectures}
        concepts={stats.concepts}
        copy={copy}
      />

      <div className="mb-6 rounded-xl border border-[var(--border)] bg-[var(--card)] p-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-medium text-[var(--foreground)]">
            {fill(copy.doneCount, { done: progress.done, total: progress.total })}
          </p>
          <p className="text-xs text-[var(--muted-foreground)]">{progress.percent}%</p>
        </div>
        <ProgressBar className="mt-2" percent={progress.percent} />
        <dl className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
          <div>
            <dt className="text-[var(--muted-foreground)]">{copy.lectureCount}</dt>
            <dd className="mt-0.5 text-base font-semibold text-[var(--foreground)]">
              {stats.lectures}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--muted-foreground)]">{copy.slidePages}</dt>
            <dd className="mt-0.5 text-base font-semibold text-[var(--foreground)]">
              {stats.slide_pages}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--muted-foreground)]">{copy.papers}</dt>
            <dd className="mt-0.5 text-base font-semibold text-[var(--foreground)]">
              {stats.papers}
              <span className="ml-1 text-[11px] font-normal text-[var(--muted-foreground)]">
                {papers.read + papers.reread}/{stats.papers}
              </span>
            </dd>
          </div>
          <div>
            <dt className="text-[var(--muted-foreground)]">{copy.quizQuestions}</dt>
            <dd className="mt-0.5 text-base font-semibold text-[var(--foreground)]">
              {stats.quiz}
            </dd>
          </div>
        </dl>
      </div>

      <div className="mb-5 flex flex-wrap items-center gap-1.5">
        {FILTER_ORDER.map((value) => {
          const labels: Record<Filter, string> = {
            all: copy.filterAll,
            slides: copy.filterSlides,
            active: copy.filterActive,
            done: copy.filterDone,
            new: copy.filterNew,
          };
          const active = filter === value;
          return (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              aria-pressed={active}
              className={`rounded-full border px-2.5 py-1 text-xs transition-colors ${
                active
                  ? "border-[var(--foreground)]/25 bg-[var(--foreground)] text-[var(--background)]"
                  : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              }`}
            >
              {labels[value]}
            </button>
          );
        })}
      </div>

      {groups.length === 0 ? (
        <p className="py-10 text-center text-sm text-[var(--muted-foreground)]">{copy.noMatches}</p>
      ) : (
        <div className="space-y-7">
          {groups.map((group) => (
            <section key={group.id}>
              <h2 className={`${PAGE_SECTION_TITLE_CLASS} mb-2`}>
                {group.name}
                {group.nameEn && group.nameEn !== group.name ? (
                  <span className="ml-2 text-[11px] font-normal text-[var(--muted-foreground)]">
                    {group.nameEn}
                  </span>
                ) : null}
              </h2>
              <ul className="divide-y divide-[var(--border)] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)]">
                {group.rows.map((row) => (
                  <li key={row.n}>
                    <Link
                      href={lectureHref(row.n)}
                      className="flex flex-wrap items-center gap-x-3 gap-y-1.5 px-3.5 py-2.5 transition-colors hover:bg-[var(--muted)]/60"
                    >
                      <span className="w-9 shrink-0 font-mono text-[12px] text-[var(--muted-foreground)]">
                        L{String(row.n).padStart(2, "0")}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[13.5px] font-medium text-[var(--foreground)]">
                          {row.zh || row.title}
                        </span>
                        {row.zh && row.title ? (
                          <span className="block truncate text-[11.5px] text-[var(--muted-foreground)]">
                            {row.title}
                          </span>
                        ) : null}
                      </span>
                      <span className="flex flex-wrap items-center gap-1.5">
                        {row.video_url ? (
                          <Badge icon={BADGE_ICONS.video}>{copy.badgeVideo}</Badge>
                        ) : null}
                        {row.slide_pages ? (
                          <Badge icon={BADGE_ICONS.slides}>
                            {row.slide_pages} {copy.badgeSlides}
                          </Badge>
                        ) : null}
                        {row.readings ? (
                          <Badge icon={BADGE_ICONS.readings}>
                            {row.readings} {copy.badgeReadings}
                          </Badge>
                        ) : null}
                        {row.quiz_count ? (
                          <Badge icon={BADGE_ICONS.quiz}>
                            {row.quiz_count} {copy.badgeQuiz}
                          </Badge>
                        ) : null}
                        {row.mastery_topic_id ? (
                          <Badge icon={BADGE_ICONS.mastery}>{copy.badgeMastery}</Badge>
                        ) : null}
                      </span>
                      {row.date ? (
                        <span className="shrink-0 text-[11px] text-[var(--muted-foreground)]">
                          {row.date}
                        </span>
                      ) : null}
                      <StatusPill status={row.status} label={statusLabel(row.status)} />
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
    </FeaturePage>
  );
}
