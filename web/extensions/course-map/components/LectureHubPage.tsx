"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { useTranslation } from "react-i18next";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  GraduationCap,
  MessageSquare,
  Network,
  NotebookPen,
  RefreshCw,
  Star,
  Target,
} from "lucide-react";
import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import { notebookRoute } from "@/lib/resource-routes";
import { masteryTopicRoute, practiceRoute } from "@/lib/learning-routes";
import { scopedUrl } from "@/lib/workspace-scope";
import {
  fetchCourseDocData,
  fetchLectureHub,
  lectureDocPath,
  lectureSlidesPdfUrl,
  patchLectureProgress,
  patchPaperProgress,
  readingMaterialRoute,
  type CourseDocData,
  type CourseReading,
  type LectureHub,
  type LectureProgress,
  type LectureStatus,
  type PaperStatus,
} from "@/extensions/course-map/api";
import { CourseMarkdownEditor } from "./CourseMarkdownEditor";
import { courseMapCopy, fill } from "./copy";
import { Card } from "./ui";

const STATUS_ORDER: LectureStatus[] = ["new", "doing", "done", "blocked"];
const PAPER_STATUS_ORDER: PaperStatus[] = ["unread", "read", "reread", "skip"];

/**
 * `/ext/course-map/lectures/[n]` — one lecture.
 *
 * Video, deck, readings and concepts are the Markdown file `lectures/NN.md`;
 * this page renders it and keeps the controls that are the
 * learner's state rather than the course's content: status, watched/slides/
 * notes flags, reading progress, and the links into Mastery, Practice and the
 * Notebook. The slide PDF is served as-is — linked, and embedded on request —
 * never converted.
 */
export function LectureHubPage({ lecture: lectureNumber }: { lecture: number }) {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const [hub, setHub] = useState<LectureHub | null>(null);
  const [doc, setDoc] = useState<CourseDocData | null>(null);
  const [progress, setProgress] = useState<LectureProgress | null>(null);
  const [readings, setReadings] = useState<CourseReading[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [revision, setRevision] = useState(0);
  const [showPdf, setShowPdf] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    void fetchLectureHub(lectureNumber)
      .then(async (body) => {
        if (!active) return;
        setHub(body);
        setProgress(body.progress);
        setReadings(body.lecture.readings);
        setError("");
        const data = await fetchCourseDocData(lectureDocPath(lectureNumber)).catch(() => null);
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lectureNumber, revision]);

  const retry = useCallback(() => setRevision((value) => value + 1), []);

  const saveProgress = useCallback(
    (patch: Partial<Pick<LectureProgress, "status" | "watched" | "slides" | "notes">>) => {
      setProgress((current) => (current ? { ...current, ...patch } : current));
      setNotice("");
      void patchLectureProgress(lectureNumber, patch)
        .then((result) => setProgress(result.progress))
        .catch(() => {
          setNotice(copy.saveFailed);
          setRevision((value) => value + 1);
        });
    },
    [copy.saveFailed, lectureNumber],
  );

  const savePaper = useCallback(
    (paperId: string, patch: { status?: PaperStatus; rating?: number }) => {
      setReadings((rows) => rows.map((row) => (row.id === paperId ? { ...row, ...patch } : row)));
      setNotice("");
      void patchPaperProgress(paperId, patch)
        .then((result) => {
          setReadings((rows) =>
            rows.map((row) =>
              row.id === paperId
                ? { ...row, paper_status: result.progress.status, rating: result.progress.rating }
                : row,
            ),
          );
        })
        .catch(() => {
          setNotice(copy.saveFailed);
          setRevision((value) => value + 1);
        });
    },
    [copy.saveFailed],
  );

  if (loading && !hub) {
    return (
      <FeaturePage>
        <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">{copy.loading}</p>
      </FeaturePage>
    );
  }

  if (!hub || !progress) {
    return (
      <FeaturePage>
        <div className="my-10 flex flex-col items-center gap-3 rounded-xl border border-dashed border-[var(--border)] px-6 py-12 text-center">
          <AlertCircle className="text-[var(--destructive)]" size={20} />
          <p className="text-sm text-[var(--foreground)]">{copy.loadFailed}</p>
          {error ? <p className="max-w-md text-xs text-[var(--muted-foreground)]">{error}</p> : null}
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

  const { lecture, navigation } = hub;
  const pdfHref = lecture.slides.path ? lectureSlidesPdfUrl(lecture.n) : "";
  // Only a deck that was imported into the workspace can be read beside the
  // chat; without both ids there is nowhere to go, so no button is drawn.
  const readingHref =
    lecture.slides.reading_material_id && lecture.slides.reading_workspace_id
      ? readingMaterialRoute(lecture.slides.reading_workspace_id, lecture.slides.reading_material_id)
      : "";
  const readingEntry = readingHref ? (
    <Link
      href={readingHref}
      className="mb-2 flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5 rounded-lg bg-[var(--primary)] px-3 py-2 text-[12.5px] font-medium text-[var(--primary-foreground)] transition-opacity hover:opacity-90"
    >
      <span className="inline-flex min-w-0 items-center gap-1.5 break-words">
        <MessageSquare size={12} /> {copy.openInReading}
      </span>
      <span className="min-w-0 break-words text-[11px] font-normal opacity-80">
        {copy.openInReadingHint}
      </span>
    </Link>
  ) : null;

  return (
    <FeaturePage>
      <div className="mb-5 flex min-w-0 flex-wrap items-center gap-4 text-xs">
        <Link
          href={scopedUrl("/ext/course-map")}
          className="inline-flex items-center gap-1.5 text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <ArrowLeft size={14} /> {copy.backToCourseMap}
        </Link>
        <span className="ml-auto flex items-center gap-2">
          {navigation.previous !== null ? (
            <Link
              href={scopedUrl(`/ext/course-map/lectures/${navigation.previous}`)}
              className="inline-flex items-center gap-0.5 rounded-lg border border-[var(--border)] px-2 py-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
            >
              <ChevronLeft size={13} /> {copy.previous}
            </Link>
          ) : null}
          {navigation.next !== null ? (
            <Link
              href={scopedUrl(`/ext/course-map/lectures/${navigation.next}`)}
              className="inline-flex items-center gap-0.5 rounded-lg border border-[var(--border)] px-2 py-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
            >
              {copy.next} <ChevronRight size={13} />
            </Link>
          ) : null}
        </span>
      </div>

      {/* The English title, module and date are the Markdown file's first
          lines; repeating them here printed each fact twice. */}
      <PageHeader
        title={`L${String(lecture.n).padStart(2, "0")} · ${lecture.zh || lecture.title}`}
        action={
          lecture.concepts.length ? (
            <Link
              href={scopedUrl("/ext/course-map/concepts")}
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--foreground)] hover:bg-[var(--muted)]"
            >
              <Network size={13} /> {copy.openConceptGraph}
            </Link>
          ) : null
        }
      />

      <div className="mb-5 flex min-w-0 flex-wrap items-center gap-1.5">
        {STATUS_ORDER.map((status) => {
          const active = progress.status === status;
          return (
            <button
              key={status}
              type="button"
              onClick={() => saveProgress({ status })}
              aria-pressed={active}
              className={
                active
                  ? "rounded-full border border-[var(--foreground)]/25 bg-[var(--foreground)] px-2.5 py-1 text-xs text-[var(--background)]"
                  : "rounded-full border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              }
            >
              {copy.status[status]}
            </button>
          );
        })}
        {notice ? (
          <span className="ml-1 text-[11px] text-[var(--destructive)]">{notice}</span>
        ) : null}
      </div>

      <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-5">
          {doc && doc.content ? (
            <CourseMarkdownEditor doc={doc} onDocChange={setDoc} />
          ) : (
            <div className="rounded-xl border border-dashed border-[var(--border)] px-6 py-10 text-center">
              <p className="text-sm text-[var(--foreground)]">{copy.mdMissing}</p>
              <p className="mt-2 text-xs text-[var(--muted-foreground)]">{copy.mdMissingHint}</p>
            </div>
          )}
        </div>

        <div className="min-w-0 space-y-5">
          <Card title={copy.checks}>
            <div className="space-y-1.5">
              <CheckRow
                label={copy.checkVideo}
                checked={progress.watched}
                onToggle={() => saveProgress({ watched: !progress.watched })}
              />
              <CheckRow
                label={copy.checkSlides}
                checked={progress.slides}
                onToggle={() => saveProgress({ slides: !progress.slides })}
              />
              <CheckRow
                label={copy.checkNotes}
                checked={progress.notes}
                onToggle={() => saveProgress({ notes: !progress.notes })}
              />
            </div>
            <button
              type="button"
              onClick={() => saveProgress({ watched: !progress.watched })}
              className={`mt-3 inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs transition-colors ${
                progress.watched
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                  : "border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)]"
              }`}
            >
              <Check size={13} />
              {progress.watched ? `${copy.watched} ✓` : copy.markWatched}
            </button>
          </Card>

          {pdfHref ? (
            <Card
              title={
                <span className="flex min-w-0 flex-wrap items-center gap-2">
                  {copy.slides}
                  {lecture.slides.pages ? (
                    <span className="text-[11px] font-normal text-[var(--muted-foreground)]">
                      {fill(copy.pages, { count: lecture.slides.pages })}
                    </span>
                  ) : null}
                </span>
              }
              action={
                <a
                  href={pdfHref}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1 text-[11px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                >
                  {copy.rawPdf} <ExternalLink size={11} />
                </a>
              }
            >
              {readingEntry}
              <button
                type="button"
                onClick={() => setShowPdf((value) => !value)}
                aria-expanded={showPdf}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1 text-[11.5px] text-[var(--foreground)] hover:bg-[var(--muted)]"
              >
                <FileText size={12} /> {showPdf ? copy.hidePdf : copy.embedPdf}
              </button>
              {showPdf ? (
                <iframe
                  src={pdfHref}
                  title={`${copy.slides} L${String(lecture.n).padStart(2, "0")}`}
                  className="mt-3 h-[70vh] w-full min-w-0 rounded-lg border border-[var(--border)]"
                />
              ) : null}
            </Card>
          ) : lecture.slides.url || readingHref ? (
            <Card title={copy.slides}>
              {readingEntry}
              {lecture.slides.url ? (
                <a
                  href={lecture.slides.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1 text-[12px] text-[var(--foreground)] hover:underline"
                >
                  {copy.rawPdf} <ExternalLink size={11} />
                </a>
              ) : null}
            </Card>
          ) : null}

          {readings.length ? (
            <Card title={copy.readingProgress}>
              <ul className="space-y-2.5">
                {readings.map((row) => {
                  const href = row.reading_material_id && row.reading_workspace_id
                    ? readingMaterialRoute(row.reading_workspace_id, row.reading_material_id)
                    : row.url || "";
                  return (
                    <li
                      key={row.id}
                      className="min-w-0 border-b border-[var(--border)] pb-2.5 last:border-0 last:pb-0"
                    >
                      <div className="flex min-w-0 items-start justify-between gap-2">
                        {href ? (
                          <a
                            href={href}
                            target={href.startsWith("http") ? "_blank" : undefined}
                            rel="noreferrer noopener"
                            className="min-w-0 flex-1 break-words text-[12.5px] font-medium text-[var(--foreground)] hover:underline"
                          >
                            {row.label || row.id}
                          </a>
                        ) : (
                          <span className="min-w-0 flex-1 break-words text-[12.5px] font-medium text-[var(--foreground)]">
                            {row.label || row.id}
                          </span>
                        )}
                        <span className="shrink-0" aria-label={copy.rating}>
                          <StarRating
                            value={row.rating}
                            onChange={(rating) => savePaper(row.id, { rating })}
                            clearLabel={copy.clearRating}
                          />
                        </span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1">
                        {PAPER_STATUS_ORDER.map((status) => {
                          const active = row.paper_status === status;
                          return (
                            <button
                              key={status}
                              type="button"
                              onClick={() => savePaper(row.id, { status })}
                              aria-pressed={active}
                              className={
                                active
                                  ? "rounded-full bg-[var(--foreground)] px-2 py-0.5 text-[10.5px] text-[var(--background)]"
                                  : "rounded-full border border-[var(--border)] px-2 py-0.5 text-[10.5px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
                              }
                            >
                              {copy.paperStatus[status]}
                            </button>
                          );
                        })}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </Card>
          ) : null}

          <Card
            title={copy.nativeLoop}
            action={
              <span className="text-[11px] text-[var(--muted-foreground)]">{copy.nativeLoopHint}</span>
            }
          >
            <ul className="space-y-1.5 text-[13px]">
              <NativeLink
                href={lecture.mastery_topic_id ? masteryTopicRoute(lecture.mastery_topic_id) : ""}
                icon={<Target size={14} />}
                label={copy.masteryTopic}
                missing={copy.missing}
              />
              <NativeLink
                href={practiceRoute()}
                icon={<GraduationCap size={14} />}
                label={`${copy.practice}${lecture.practice_category_id ? ` · L${String(lecture.n).padStart(2, "0")}` : ""}`}
                hint={copy.practiceHint}
              />
              <NativeLink
                href={lecture.notebook_id ? scopedUrl(notebookRoute(lecture.notebook_id)) : ""}
                icon={<NotebookPen size={14} />}
                label={copy.notebook}
                missing={copy.missing}
              />
              <NativeLink
                href={scopedUrl("/chat")}
                icon={<MessageSquare size={14} />}
                label={copy.chat}
              />
            </ul>
          </Card>

          {lecture.concepts.length ? (
            <Card
              title={copy.concepts}
              action={
                <Link
                  href={scopedUrl("/ext/course-map/concepts")}
                  className="inline-flex items-center gap-1 text-[11px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                >
                  <Network size={11} /> {copy.openConceptGraph} <ArrowRight size={11} />
                </Link>
              }
            >
              <ul className="flex min-w-0 flex-wrap gap-1.5">
                {lecture.concepts.map((concept) => (
                  <li key={concept.id} className="min-w-0">
                    <Link
                      href={scopedUrl(
                        `/ext/course-map/concepts?focus=${encodeURIComponent(concept.id)}`,
                      )}
                      className="inline-flex max-w-full items-center rounded-md bg-[var(--muted)] px-1.5 py-0.5 text-[11.5px] text-[var(--foreground)] hover:bg-[var(--muted)]/70"
                    >
                      <span className="min-w-0 break-words">{concept.zh || concept.name}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}
        </div>
      </div>
    </FeaturePage>
  );
}

function CheckRow({
  label,
  checked,
  onToggle,
}: {
  label: string;
  checked: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-pressed={checked}
      className="flex w-full min-w-0 items-center gap-2 rounded-lg px-1 py-1 text-left text-[12.5px] text-[var(--foreground)] hover:bg-[var(--muted)]/60"
    >
      <span
        className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
          checked
            ? "border-emerald-500/60 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
            : "border-[var(--border)]"
        }`}
      >
        {checked ? <Check size={11} /> : null}
      </span>
      <span className="min-w-0 break-words">{label}</span>
    </button>
  );
}

function StarRating({
  value,
  onChange,
  clearLabel,
}: {
  value: number;
  onChange: (rating: number) => void;
  clearLabel: string;
}) {
  return (
    <span className="flex items-center gap-0.5">
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          onClick={() => onChange(value === star ? 0 : star)}
          aria-label={`${star}★`}
          className={`p-0.5 ${
            star <= value ? "text-amber-500" : "text-[var(--muted-foreground)] opacity-50"
          }`}
        >
          <Star size={12} fill={star <= value ? "currentColor" : "none"} />
        </button>
      ))}
      {value ? (
        <button
          type="button"
          onClick={() => onChange(0)}
          className="ml-0.5 text-[10px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          {clearLabel}
        </button>
      ) : null}
    </span>
  );
}

function NativeLink({
  href,
  icon,
  label,
  hint,
  missing,
}: {
  href: string;
  icon: ReactNode;
  label: string;
  hint?: string;
  missing?: string;
}) {
  if (!href) {
    return (
      <li className="flex min-w-0 items-center gap-2 text-[var(--muted-foreground)]">
        {icon}
        <span className="min-w-0 break-words">{label}</span>
        {missing ? <span className="text-[11px] opacity-70">· {missing}</span> : null}
      </li>
    );
  }
  return (
    <li className="flex min-w-0 items-center gap-2">
      {icon}
      <Link href={href} className="min-w-0 break-words hover:underline">
        {label}
      </Link>
      {hint ? (
        <span className="min-w-0 truncate text-[11px] text-[var(--muted-foreground)]">{hint}</span>
      ) : null}
    </li>
  );
}
