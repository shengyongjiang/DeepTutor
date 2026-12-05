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
  page: number;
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
    throw new Error(message);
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
