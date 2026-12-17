import { activeWorkspaceId, scopedUrl } from "@/lib/workspace-scope";
import { apiFetch } from "@/lib/api";

/**
 * The Course Map: one course imported into one Space, plus the learner's own
 * progress. Every read is scoped by ``dt_workspace`` — a Space either has a
 * course map or it does not, and the sidebar asks before offering the page.
 */

const BASE = "/api/course-map";

export type LectureStatus = "new" | "doing" | "done" | "blocked";
export type PaperStatus = "unread" | "read" | "reread" | "skip";

export interface CourseIdentity {
  slug: string;
  name: string;
  title: string;
  semester: string;
  updated_at: string;
  course_url: string;
}

export interface CourseStats {
  lectures: number;
  slide_pages: number;
  papers: number;
  quiz: number;
  concepts: number;
}

export interface CourseProgressStats {
  total: number;
  new: number;
  doing: number;
  done: number;
  blocked: number;
  watched: number;
  slides: number;
  notes: number;
  percent: number;
}

export interface CoursePaperStats {
  unread: number;
  read: number;
  reread: number;
  skip: number;
  rated: number;
}

export interface CourseModule {
  id: string;
  name: string;
  name_en: string;
  lectures: number[];
}

export interface CourseLectureSummary {
  n: number;
  title: string;
  zh: string;
  module: string;
  date: string;
  status: LectureStatus;
  watched: boolean;
  slides_done: boolean;
  notes_done: boolean;
  updated_at: string;
  video_url: string;
  video_seconds: number;
  slide_pages: number;
  has_slides: boolean;
  readings: number;
  readings_required: number;
  quiz_count: number;
  concepts: number;
  mastery_topic_id: string;
  practice_category_id: number | null;
  notebook_id: string;
}

export interface CourseMapOverview {
  configured: true;
  course: CourseIdentity;
  stats: CourseStats;
  progress: CourseProgressStats;
  papers: CoursePaperStats;
  modules: CourseModule[];
  lectures: CourseLectureSummary[];
}

export interface UnconfiguredCourseMap {
  configured: false;
}

export type CourseMapResponse = CourseMapOverview | UnconfiguredCourseMap;

export interface LectureVideo {
  url: string;
  label: string;
  seconds: number;
  title: string;
}

export interface LectureVideos {
  youtube: string;
  en: LectureVideo | null;
  zh: LectureVideo | null;
}

export interface OutlineRow {
  p: number;
  title: string;
  section: string;
}

export interface LectureSlides {
  label: string;
  pages: number;
  path: string;
  url: string;
  reading_workspace_id: string;
  reading_material_id: string;
  outline: OutlineRow[];
}

export interface CourseReading {
  id: string;
  label: string;
  type: string;
  required: boolean;
  pages: number;
  url: string;
  path: string;
  reading_workspace_id: string;
  reading_material_id: string;
  note: string;
  paper_status: PaperStatus;
  rating: number;
  paper_updated_at: string;
}

export interface CourseConcept {
  id: string;
  name: string;
  zh: string;
  definition: string;
  /** First slide page, for the hub's jump link. */
  page: number;
  pages: number[];
  cluster: string;
  cluster_zh: string;
  why: string;
  pre: string[];
  vs: string[];
}

export interface CourseCheck {
  id: string;
  label: string;
  done: boolean;
}

export interface LectureProgress {
  status: LectureStatus;
  watched: boolean;
  slides: boolean;
  notes: boolean;
  updated_at: string;
}

export interface LectureHub {
  configured: true;
  course: CourseIdentity;
  lecture: {
    n: number;
    title: string;
    zh: string;
    module: string;
    date: string;
    videos: LectureVideos;
    slides: LectureSlides;
    readings: CourseReading[];
    concepts: CourseConcept[];
    checks: CourseCheck[];
    mastery_topic_id: string;
    practice_category_id: number | null;
    quiz_count: number;
    notebook_id: string;
  };
  progress: LectureProgress;
  navigation: {
    total: number;
    previous: number | null;
    next: number | null;
  };
}

export class CourseMapRequestError extends Error {
  status: number;
  detail: string;

  constructor(message: string, status: number) {
    super(message);
    this.name = "CourseMapRequestError";
    this.status = status;
    this.detail = message;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(scopedUrl(`${BASE}${path}`), {
    cache: "no-store",
    ...init,
    headers: init?.body
      ? { "Content-Type": "application/json", ...init.headers }
      : init?.headers,
  });
  if (!response.ok) {
    let message = `Request failed: ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // A proxy or a gateway answered; the status is all we have.
    }
    throw new CourseMapRequestError(message, response.status);
  }
  return (await response.json()) as T;
}

/** The whole map, or ``{configured: false}`` for a Space without a course. */
export function fetchCourseMap(): Promise<CourseMapResponse> {
  return request<CourseMapResponse>("");
}

export function fetchLectureHub(lecture: number): Promise<LectureHub> {
  return request<LectureHub>(`/lectures/${lecture}`);
}

export function patchLectureProgress(
  lecture: number,
  patch: Partial<Pick<LectureProgress, "status" | "watched" | "slides" | "notes">>,
): Promise<{ lecture: number; progress: LectureProgress }> {
  return request(`/lectures/${lecture}/progress`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function patchPaperProgress(
  paperId: string,
  patch: { status?: PaperStatus; rating?: number },
): Promise<{ paper_id: string; progress: { status: PaperStatus; rating: number } }> {
  return request(`/papers/${encodeURIComponent(paperId)}/progress`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

/** Where the raw slide PDF is served, for a ``#page=N`` fallback link. */
export function lectureSlidesPdfUrl(lecture: number): string {
  return scopedUrl(`${BASE}/lectures/${lecture}/pdf`, activeWorkspaceId());
}

export type CourseDocKind = "outline" | "lecture" | "concepts" | "doc";

/** One file of the course's Markdown export (``scripts/course_md_export.py``). */
export interface CourseDocFile {
  path: string;
  title: string;
  kind: CourseDocKind;
  lecture: number | null;
}

/** `lectures/03.md` — the export's file name for one lecture. */
export function lectureDocPath(lecture: number): string {
  return `lectures/${String(lecture).padStart(2, "0")}.md`;
}

/** One Markdown export file with the metadata the editor needs. */
export interface CourseDocData {
  path: string;
  content: string;
  locked: boolean;
  mtime: number;
  size: number;
}

/** One file's raw Markdown plus its lock state, mtime and size. */
export async function fetchCourseDocData(path: string): Promise<CourseDocData> {
  const response = await apiFetch(
    scopedUrl(`${BASE}/md?path=${encodeURIComponent(path)}`, activeWorkspaceId()),
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new CourseMapRequestError(`Request failed: ${response.status}`, response.status);
  }
  const content = await response.text();
  const locked = response.headers.get("x-course-map-locked") === "true";
  const rawMtime = response.headers.get("x-course-map-mtime");
  const rawSize = response.headers.get("x-course-map-size");
  const parsedMtime = rawMtime === null ? Number.NaN : Number(rawMtime);
  const parsedSize = rawSize === null ? Number.NaN : Number(rawSize);
  return {
    path,
    content,
    locked,
    mtime: Number.isFinite(parsedMtime) ? parsedMtime : Date.now() / 1000,
    size: Number.isFinite(parsedSize) ? parsedSize : content.length,
  };
}

/** One file's raw Markdown text, as written by the exporter. */
export async function fetchCourseDoc(path: string): Promise<string> {
  return (await fetchCourseDocData(path)).content;
}

export interface SaveCourseDocResult {
  path: string;
  locked: boolean;
  mtime: number;
  size: number;
}

/** Save one Markdown file; a stale ``baseMtime`` makes the server answer 409. */
export function saveCourseDoc(
  path: string,
  content: string,
  baseMtime: number,
): Promise<SaveCourseDocResult> {
  return request<SaveCourseDocResult>("/md", {
    method: "PUT",
    body: JSON.stringify({ path, content, base_mtime: baseMtime }),
  });
}

export interface CourseDocLockResult {
  path: string;
  locked: boolean;
  locked_at: string | null;
  locked_by: string | null;
  mtime: number;
  size: number;
}

/** Protect (or release) one file from the Markdown exporter. */
export function setCourseDocLock(path: string, locked: boolean): Promise<CourseDocLockResult> {
  return request<CourseDocLockResult>("/md/lock", {
    method: "POST",
    body: JSON.stringify({ path, locked }),
  });
}

export type ConceptLevel = 0 | 1 | 2 | 3;

export interface ConceptCluster {
  id: string;
  zh: string;
  en: string;
  color: string;
  order: number;
}

/** One concept, enriched with its mastery and the lecture it jumps back to. */
export interface ConceptNode {
  id: string;
  zh: string;
  en: string;
  cluster: string;
  cluster_zh: string;
  lecture: number;
  lecture_title: string;
  lecture_status: LectureStatus;
  mastery_topic_id: string;
  reading_workspace_id: string;
  reading_material_id: string;
  has_raw_pdf: boolean;
  pages: number[];
  definition: string;
  why: string;
  /** Prerequisite concept ids; the dependents are the reverse of these. */
  pre: string[];
  /** Concept ids this one is easily confused with (undirected). */
  vs: string[];
  level: ConceptLevel;
}

export interface ConceptEdge {
  source: string;
  target: string;
  kind: "pre" | "vs";
}

export interface ConceptGraphStats {
  total: number;
  /** Counts per level: 未学 / 见过 / 能讲 / 能用. */
  levels: [number, number, number, number];
  pre_edges: number;
  vs_edges: number;
}

export interface ConceptGraphOverview {
  configured: true;
  course: CourseIdentity;
  clusters: ConceptCluster[];
  concepts: ConceptNode[];
  edges: ConceptEdge[];
  stats: ConceptGraphStats;
}

export type ConceptGraphResponse = ConceptGraphOverview | UnconfiguredCourseMap;

/** The whole concept graph, or ``{configured: false}`` for a Space without one. */
export function fetchConceptGraph(): Promise<ConceptGraphResponse> {
  return request<ConceptGraphResponse>("/concepts");
}

export interface ConceptProgressResponse {
  concept: ConceptNode;
  progress: { level: ConceptLevel; updated_at: string };
  stats: ConceptGraphStats;
}

/** Save one concept's level; the reply carries the new KPIs as well. */
export function patchConceptProgress(
  conceptId: string,
  level: ConceptLevel,
): Promise<ConceptProgressResponse> {
  return request(`/concepts/${encodeURIComponent(conceptId)}/progress`, {
    method: "PATCH",
    body: JSON.stringify({ level }),
  });
}

/** ``/learning/reading/<collection>?material=<id>&page=N``, workspace-scoped. */
export function readingMaterialRoute(
  collectionId: string,
  materialId: string,
  page?: number,
): string {
  if (!collectionId || !materialId) return "";
  const workspaceId = activeWorkspaceId();
  const params = new URLSearchParams({ material: materialId });
  if (page && page > 0) params.set("page", String(page));
  const path = `/learning/reading/${encodeURIComponent(collectionId)}?${params}`;
  return scopedUrl(path, workspaceId);
}
