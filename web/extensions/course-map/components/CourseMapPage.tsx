"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useTranslation } from "react-i18next";
import { AlertCircle, ArrowLeft, RefreshCw } from "lucide-react";
import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import { scopedUrl } from "@/lib/workspace-scope";
import {
  fetchCourseDocData,
  fetchCourseMap,
  type CourseDocData,
  type CourseMapOverview,
} from "@/extensions/course-map/api";
import { CourseMarkdownEditor } from "./CourseMarkdownEditor";
import { CourseSurfaceTabs } from "./CourseSurfaceTabs";
import { courseMapCopy, fill } from "./copy";
import { ProgressBar } from "./ui";

/** The exporter's file name for the outline. */
const OUTLINE_DOC = "index.md";

/**
 * `/ext/course-map` — the course this Space imported.
 *
 * The outline itself is `courses/md/index.md` written by
 * `scripts/course_md_export.py`: modules, lecture tables and cluster counters
 * all come from that file, so the same text opens in any editor. This page
 * keeps only what Markdown cannot hold — the header, the switch to the concept
 * graph and the learner's own progress.
 */
export function CourseMapPage() {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const [course, setCourse] = useState<CourseMapOverview | null>(null);
  const [doc, setDoc] = useState<CourseDocData | null>(null);
  const [unconfigured, setUnconfigured] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    void fetchCourseMap()
      .then(async (body) => {
        if (!active) return;
        if (!body.configured) {
          setCourse(null);
          setUnconfigured(true);
          return;
        }
        setCourse(body);
        setUnconfigured(false);
        // A course can be imported before it is exported to Markdown; that is
        // a missing file to explain, not a page that failed to load.
        const data = await fetchCourseDocData(OUTLINE_DOC).catch(() => null);
        if (active) setDoc(data);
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

      <div className="mb-6 min-w-0 rounded-xl border border-[var(--border)] bg-[var(--card)] p-4">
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

      {doc && doc.content ? (
        <CourseMarkdownEditor doc={doc} onDocChange={setDoc} />
      ) : (
        <div className="rounded-xl border border-dashed border-[var(--border)] px-6 py-10 text-center">
          <p className="text-sm text-[var(--foreground)]">{copy.mdMissing}</p>
          <p className="mt-2 text-xs text-[var(--muted-foreground)]">{copy.mdMissingHint}</p>
        </div>
      )}
    </FeaturePage>
  );
}
