"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useTranslation } from "react-i18next";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  ExternalLink,
  GraduationCap,
  MessageSquare,
  Network,
  NotebookPen,
  RefreshCw,
  Star,
  Target,
} from "lucide-react";
import {
  FeaturePage,
  PAGE_SECTION_TITLE_CLASS,
  PageHeader,
} from "@/components/layout/FeaturePage";
import { notebookRoute } from "@/lib/resource-routes";
import { masteryTopicRoute, practiceRoute } from "@/lib/learning-routes";
import { scopedUrl } from "@/lib/workspace-scope";
import {
  fetchLectureHub,
  lectureSlidesPdfUrl,
  patchLectureProgress,
  patchPaperProgress,
  readingMaterialRoute,
  type CourseConcept,
  type CourseReading,
  type LectureHub,
  type LectureProgress,
  type LectureStatus,
  type PaperStatus,
} from "@/extensions/course-map/api";
import { courseMapCopy, fill, formatDuration } from "./copy";
import { Badge, Card, StatusPill } from "./ui";

const YOUTUBE_LABEL = "YouTube";

const STATUS_ORDER: LectureStatus[] = ["new", "doing", "done", "blocked"];
const PAPER_STATUS_ORDER: PaperStatus[] = ["unread", "read", "reread", "skip"];

/** Primary target for one slide page: native Reading, else the source PDF. */
function slideLinks(
  hub: LectureHub,
  page: number,
): { primary: string; secondary: string } {
  const { slides } = hub.lecture;
  const reading =
    slides.reading_material_id && slides.reading_workspace_id
      ? readingMaterialRoute(slides.reading_workspace_id, slides.reading_material_id, page)
      : "";
  const pdf = slides.path ? `${lectureSlidesPdfUrl(hub.lecture.n)}#page=${page}` : "";
  const external = slides.url || "";
  if (reading) return { primary: reading, secondary: pdf || external };
  return { primary: pdf || external, secondary: pdf && external ? external : "" };
}

function readingTarget(row: CourseReading): string {
  if (row.reading_material_id && row.reading_workspace_id) {
    return readingMaterialRoute(row.reading_workspace_id, row.reading_material_id);
  }
  return row.url || "";
}

export function LectureHubPage({ lecture: lectureNumber }: { lecture: number }) {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const [hub, setHub] = useState<LectureHub | null>(null);
  const [progress, setProgress] = useState<LectureProgress | null>(null);
  const [readings, setReadings] = useState<CourseReading[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [revision, setRevision] = useState(0);
  const [copied, setCopied] = useState(false);
  const [openConcept, setOpenConcept] = useState<string>("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    void fetchLectureHub(lectureNumber)
      .then((body) => {
        if (!active) return;
        setHub(body);
        setProgress(body.progress);
        setReadings(body.lecture.readings);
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
      setReadings((rows) =>
        rows.map((row) => (row.id === paperId ? { ...row, ...patch } : row)),
      );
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

  /** Outline grouped by the deck's own sections, in page order. */
  const outlineGroups = useMemo(() => {
    const rows = hub?.lecture.slides.outline ?? [];
    const groups: { section: string; rows: typeof rows }[] = [];
    for (const row of rows) {
      const section = (row.section || "").trim();
      const last = groups[groups.length - 1];
      if (!last || last.section !== section) groups.push({ section, rows: [row] });
      else last.rows.push(row);
    }
    return groups;
  }, [hub]);

  const copyOutline = useCallback(() => {
    if (!hub) return;
    const text = hub.lecture.slides.outline
      .map((row) => `p.${row.p}\t${row.section ? `${row.section} · ` : ""}${row.title}`)
      .join("\n");
    void navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    });
  }, [hub]);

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
  const slides = lecture.slides;
  const deckLink = slides.reading_material_id && slides.reading_workspace_id
    ? readingMaterialRoute(slides.reading_workspace_id, slides.reading_material_id)
    : slides.path
      ? lectureSlidesPdfUrl(lecture.n)
      : slides.url || "";
  const savedNotice = notice;

  return (
    <FeaturePage>
      <div className="mb-5 flex flex-wrap items-center gap-4 text-xs">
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

      <PageHeader
        title={`L${String(lecture.n).padStart(2, "0")} · ${lecture.zh || lecture.title}`}
        description={lecture.zh && lecture.title ? lecture.title : undefined}
        meta={
          <span className="flex flex-wrap items-center gap-2 text-xs text-[var(--muted-foreground)]">
            {lecture.module ? <span>{lecture.module}</span> : null}
            {lecture.date ? <span>· {lecture.date}</span> : null}
          </span>
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-1.5">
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
        {savedNotice ? (
          <span className="ml-1 text-[11px] text-[var(--destructive)]">{savedNotice}</span>
        ) : null}
      </div>

      <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-5">
          <Card title={copy.videos}>
            <div className="space-y-2">
              {lecture.videos.youtube ? (
                <VideoRow
                  href={lecture.videos.youtube}
                  label={copy.officialVideo}
                  title={YOUTUBE_LABEL}
                  seconds={Math.max(
                    lecture.videos.zh?.seconds ?? 0,
                    lecture.videos.en?.seconds ?? 0,
                  )}
                />
              ) : null}
              {lecture.videos.zh ? (
                <VideoRow
                  href={lecture.videos.zh.url}
                  label={copy.chineseDub}
                  title={lecture.videos.zh.title || copy.chineseDub}
                  seconds={lecture.videos.zh.seconds}
                />
              ) : null}
              {lecture.videos.en ? (
                <VideoRow
                  href={lecture.videos.en.url}
                  label={copy.englishAudio}
                  title={lecture.videos.en.title || copy.englishAudio}
                  seconds={lecture.videos.en.seconds}
                />
              ) : null}
              {!lecture.videos.youtube && !lecture.videos.zh && !lecture.videos.en ? (
                <p className="text-xs text-[var(--muted-foreground)]">{copy.missing}</p>
              ) : null}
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

          <Card
            title={
              <span className="flex min-w-0 flex-wrap items-center gap-2">
                {copy.slides}
                {slides.pages ? <Badge>{fill(copy.pages, { count: slides.pages })}</Badge> : null}
              </span>
            }
            action={
              <span className="flex min-w-0 max-w-full flex-wrap items-center gap-x-2 gap-y-1.5">
                {slides.outline.length ? (
                  <button
                    type="button"
                    onClick={copyOutline}
                    className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
                  >
                    <Copy size={12} /> {copied ? copy.outlineCopied : copy.copyOutline}
                  </button>
                ) : null}
                {deckLink ? (
                  <a
                    href={deckLink}
                    target={deckLink.startsWith("http") ? "_blank" : undefined}
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1 text-[11px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                  >
                    {copy.rawPdf} <ExternalLink size={11} />
                  </a>
                ) : null}
              </span>
            }
          >
            {outlineGroups.length === 0 ? (
              <p className="text-xs text-[var(--muted-foreground)]">{copy.outlineEmpty}</p>
            ) : (
              <div className="space-y-3">
                {outlineGroups.map((group, index) => (
                  <div key={`${group.section}-${index}`}>
                    {group.section ? (
                      <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-[var(--muted-foreground)]">
                        {group.section}
                      </p>
                    ) : null}
                    <ul className="space-y-0.5">
                      {group.rows.map((row) => {
                        const links = slideLinks(hub, row.p);
                        return (
                          <li key={row.p} className="group flex min-w-0 items-start gap-2 text-xs">
                            <span className="mt-px w-9 shrink-0 font-mono text-[11px] text-[var(--muted-foreground)]">
                              {`p.${row.p}`}
                            </span>
                            {links.primary ? (
                              <a
                                href={links.primary}
                                target={links.primary.startsWith("http") ? "_blank" : undefined}
                                rel="noreferrer noopener"
                                className="min-w-0 max-w-full flex-1 break-words rounded px-1 py-0.5 text-[var(--foreground)] hover:bg-[var(--muted)]"
                              >
                                {row.title || `p.${row.p}`}
                              </a>
                            ) : (
                              <span className="min-w-0 max-w-full flex-1 break-words px-1 py-0.5 text-[var(--foreground)]">
                                {row.title || `p.${row.p}`}
                              </span>
                            )}
                            {links.secondary ? (
                              <a
                                href={links.secondary}
                                target="_blank"
                                rel="noreferrer noopener"
                                aria-label={`${copy.rawPdf} p.${row.p}`}
                                className="mt-px shrink-0 text-[var(--muted-foreground)] opacity-0 transition-opacity hover:text-[var(--foreground)] group-hover:opacity-100 focus-visible:opacity-100"
                              >
                                <ExternalLink size={11} />
                              </a>
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card title={copy.readings}>
            {readings.length === 0 ? (
              <p className="text-xs text-[var(--muted-foreground)]">{copy.missing}</p>
            ) : (
              <ul className="space-y-3">
                {readings.map((row) => {
                  const href = readingTarget(row);
                  return (
                    <li key={row.id} className="border-b border-[var(--border)] pb-3 last:border-0 last:pb-0">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge>{row.required ? copy.required : copy.optional}</Badge>
                            {row.pages ? (
                              <span className="text-[11px] text-[var(--muted-foreground)]">
                                {fill(copy.pages, { count: row.pages })}
                              </span>
                            ) : null}
                            {!row.reading_material_id ? (
                              <span className="text-[11px] text-[var(--muted-foreground)]">
                                {copy.notInReading}
                              </span>
                            ) : null}
                          </div>
                          {href ? (
                            <a
                              href={href}
                              target={href.startsWith("http") ? "_blank" : undefined}
                              rel="noreferrer noopener"
                              className="mt-1 block truncate text-[13px] font-medium text-[var(--foreground)] hover:underline"
                            >
                              {row.label || row.id}
                            </a>
                          ) : (
                            <span className="mt-1 block truncate text-[13px] font-medium text-[var(--foreground)]">
                              {row.label || row.id}
                            </span>
                          )}
                          {row.note ? (
                            <p className="mt-0.5 line-clamp-2 text-[11.5px] text-[var(--muted-foreground)]">
                              {row.note}
                            </p>
                          ) : null}
                        </div>
                        <div className="flex shrink-0 items-center gap-0.5" aria-label={copy.rating}>
                          <StarRating
                            value={row.rating}
                            onChange={(rating) => savePaper(row.id, { rating })}
                            clearLabel={copy.clearRating}
                          />
                        </div>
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
                                  ? "rounded-full bg-[var(--foreground)] px-2 py-0.5 text-[11px] text-[var(--background)]"
                                  : "rounded-full border border-[var(--border)] px-2 py-0.5 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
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
            )}
          </Card>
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
            {lecture.checks.length ? (
              <div className="mt-3 border-t border-[var(--border)] pt-2.5">
                <p className="mb-1.5 text-[11px] uppercase tracking-wide text-[var(--muted-foreground)]">
                  {copy.checkRepo}
                </p>
                <ul className="space-y-1 text-[11.5px] text-[var(--muted-foreground)]">
                  {lecture.checks.map((row, index) => (
                    <li key={row.id || index} className="flex items-start gap-1.5">
                      <span className={row.done ? "text-emerald-600" : "opacity-40"}>
                        {row.done ? "✓" : "○"}
                      </span>
                      <span className="min-w-0 break-words">{row.label}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </Card>

          <Card
            title={copy.nativeLoop}
            action={<span className="text-[11px] text-[var(--muted-foreground)]">{copy.nativeLoopHint}</span>}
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

          <Card
            title={copy.concepts}
            action={
              lecture.concepts.length ? (
                <Link
                  href={scopedUrl("/ext/course-map/concepts")}
                  className="inline-flex items-center gap-1 text-[11px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                >
                  <Network size={11} />
                  {copy.openConceptGraph}
                  <ArrowRight size={11} />
                </Link>
              ) : null
            }
          >
            {lecture.concepts.length === 0 ? (
              <p className="text-xs text-[var(--muted-foreground)]">{copy.missing}</p>
            ) : (
              <ul className="space-y-1.5">
                {lecture.concepts.map((concept) => (
                  <ConceptRow
                    key={concept.id}
                    concept={concept}
                    open={openConcept === concept.id}
                    onToggle={() =>
                      setOpenConcept((current) => (current === concept.id ? "" : concept.id))
                    }
                    jump={
                      concept.page
                        ? slideLinks(hub, concept.page).primary
                        : deckLink
                    }
                    jumpLabel={copy.conceptJump}
                    graphHref={scopedUrl(`/ext/course-map/concepts?focus=${encodeURIComponent(concept.id)}`)}
                    graphLabel={copy.graphFocus}
                  />
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </FeaturePage>
  );
}

function VideoRow({
  href,
  label,
  title,
  seconds,
}: {
  href: string;
  label: string;
  title: string;
  seconds: number;
}) {
  const duration = formatDuration(seconds);
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer noopener"
      className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-[var(--border)] px-2.5 py-2 text-xs transition-colors hover:bg-[var(--muted)]"
    >
      <span className="max-w-[45%] shrink-0 truncate rounded-md bg-[var(--muted)] px-1.5 py-0.5 text-[11px] text-[var(--muted-foreground)]">
        {label}
      </span>
      <span className="min-w-0 flex-1 truncate text-[var(--foreground)]">{title}</span>
      {duration ? (
        <span className="shrink-0 text-[11px] text-[var(--muted-foreground)]">{duration}</span>
      ) : null}
      <ExternalLink size={12} className="shrink-0 text-[var(--muted-foreground)]" />
    </a>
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
    <label className="flex cursor-pointer items-center gap-2 rounded-lg px-1 py-1 text-[13px] hover:bg-[var(--muted)]/60">
      <input
        type="checkbox"
        checked={checked}
        onChange={onToggle}
        className="h-3.5 w-3.5 accent-[var(--primary)]"
      />
      <span className="text-[var(--foreground)]">{label}</span>
    </label>
  );
}

function StarRating({
  value,
  onChange,
  clearLabel,
}: {
  value: number;
  onChange: (value: number) => void;
  clearLabel: string;
}) {
  return (
    <span className="inline-flex items-center">
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          aria-label={`${star}★`}
          onClick={() => onChange(value === star ? 0 : star)}
          className="p-0.5"
        >
          <Star
            size={13}
            strokeWidth={1.6}
            className={
              star <= value
                ? "fill-amber-400 text-amber-500"
                : "text-[var(--muted-foreground)] hover:text-amber-500"
            }
          />
        </button>
      ))}
      {value ? (
        <button
          type="button"
          onClick={() => onChange(0)}
          className="ml-1 text-[10px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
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
  icon: React.ReactNode;
  label: string;
  hint?: string;
  missing?: string;
}) {
  if (!href) {
    return (
      <li className="flex items-center gap-2 px-1 py-0.5 text-[var(--muted-foreground)]/60">
        {icon}
        <span className="min-w-0 flex-1 truncate">{label}</span>
        <span className="text-[11px]">{missing}</span>
      </li>
    );
  }
  return (
    <li>
      <Link
        href={href}
        className="flex items-center gap-2 rounded-lg px-1 py-1 text-[var(--foreground)] hover:bg-[var(--muted)]/60"
      >
        {icon}
        <span className="min-w-0 flex-1 truncate">{label}</span>
        <ArrowRight size={12} className="shrink-0 text-[var(--muted-foreground)]" />
      </Link>
      {hint ? (
        <p className="ml-6 text-[11px] text-[var(--muted-foreground)]">{hint}</p>
      ) : null}
    </li>
  );
}

function ConceptRow({
  concept,
  open,
  onToggle,
  jump,
  jumpLabel,
  graphHref,
  graphLabel,
}: {
  concept: CourseConcept;
  open: boolean;
  onToggle: () => void;
  jump: string;
  jumpLabel: string;
  graphHref: string;
  graphLabel: string;
}) {
  return (
    <li className="rounded-lg border border-[var(--border)]">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-2 py-1.5 text-left text-[12.5px] hover:bg-[var(--muted)]/60"
      >
        <span className="min-w-0 flex-1 truncate text-[var(--foreground)]">
          {concept.zh || concept.name}
        </span>
        {concept.page ? (
          <span className="shrink-0 font-mono text-[10.5px] text-[var(--muted-foreground)]">
            {`p.${concept.page}`}
          </span>
        ) : null}
        <ChevronRight
          size={12}
          className={`shrink-0 text-[var(--muted-foreground)] transition-transform ${open ? "rotate-90" : ""}`}
        />
      </button>
      {open ? (
        <div className="border-t border-[var(--border)] px-2.5 py-2 text-[11.5px] text-[var(--muted-foreground)]">
          {concept.name && concept.zh ? (
            <p className="mb-1 font-medium text-[var(--foreground)]">{concept.name}</p>
          ) : null}
          <p className="whitespace-pre-line">{concept.definition || concept.name}</p>
          {graphHref ? (
            <Link
              href={graphHref}
              className="mt-1.5 inline-flex items-center gap-1 text-[var(--foreground)] hover:underline"
            >
              <Network size={10} /> {graphLabel}
            </Link>
          ) : null}
          {jump ? (
            <a
              href={jump}
              target={jump.startsWith("http") ? "_blank" : undefined}
              rel="noreferrer noopener"
              className="mt-1.5 inline-flex items-center gap-1 text-[var(--foreground)] hover:underline"
            >
              {jumpLabel} <ExternalLink size={10} />
            </a>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}
