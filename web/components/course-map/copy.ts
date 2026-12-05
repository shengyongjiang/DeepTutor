import type { LectureStatus, PaperStatus } from "@/lib/course-map-api";

/**
 * The Course Map's own copy table.
 *
 * An imported course is one learner's own material, and this surface adds a
 * hundred labels that only exist here. Shipping them through `locales/*` would
 * mean thirteen catalog entries per label — including the eleven languages
 * nobody translates this feature into — for text nobody outside this page
 * reads. Two languages, kept beside the page, is the honest shape.
 */
export interface CourseMapCopy {
  courseMap: string;
  backToLearning: string;
  backToCourseMap: string;
  subtitle: string;
  unconfigured: string;
  unconfiguredHint: string;
  loading: string;
  loadFailed: string;
  retry: string;
  lectureCount: string;
  slidePages: string;
  papers: string;
  quizQuestions: string;
  doneCount: string;
  filterAll: string;
  filterSlides: string;
  filterActive: string;
  filterDone: string;
  filterNew: string;
  noMatches: string;
  otherModule: string;
  badgeVideo: string;
  badgeSlides: string;
  badgeReadings: string;
  badgeQuiz: string;
  badgeMastery: string;
  status: Record<LectureStatus, string>;
  paperStatus: Record<PaperStatus, string>;
  lecture: string;
  previous: string;
  next: string;
  videos: string;
  officialVideo: string;
  chineseDub: string;
  englishAudio: string;
  markWatched: string;
  watched: string;
  slides: string;
  slidesLabel: string;
  copyOutline: string;
  outlineCopied: string;
  rawPdf: string;
  outlineEmpty: string;
  readings: string;
  required: string;
  optional: string;
  pages: string;
  openInReading: string;
  openExternal: string;
  notInReading: string;
  checks: string;
  checkVideo: string;
  checkSlides: string;
  checkNotes: string;
  checkRepo: string;
  nativeLoop: string;
  nativeLoopHint: string;
  masteryTopic: string;
  practice: string;
  practiceHint: string;
  notebook: string;
  chat: string;
  missing: string;
  concepts: string;
  conceptJump: string;
  saveFailed: string;
  saved: string;
  rating: string;
  clearRating: string;
}

const en: CourseMapCopy = {
  courseMap: "Course Map",
  backToLearning: "Personalized Learning",
  backToCourseMap: "Course Map",
  subtitle:
    "One course end to end: lectures, slides, papers, and the state of your own study.",
  unconfigured: "This Space has no course map yet.",
  unconfiguredHint:
    "Import one with scripts/import_study_space_course_map.py, then reload this page.",
  loading: "Loading the course…",
  loadFailed: "The course map could not be loaded.",
  retry: "Retry",
  lectureCount: "Lectures",
  slidePages: "Slide pages",
  papers: "Papers",
  quizQuestions: "Questions",
  doneCount: "{{done}} / {{total}} done",
  filterAll: "All",
  filterSlides: "With slides",
  filterActive: "In progress & blocked",
  filterDone: "Done",
  filterNew: "Not started",
  noMatches: "No lecture matches this filter.",
  otherModule: "Other lectures",
  badgeVideo: "video",
  badgeSlides: "slides",
  badgeReadings: "readings",
  badgeQuiz: "questions",
  badgeMastery: "mastery",
  status: { new: "Not started", doing: "In progress", done: "Done", blocked: "Blocked" },
  paperStatus: {
    unread: "Unread",
    read: "Read",
    reread: "Reread",
    skip: "No need to reread",
  },
  lecture: "Lecture",
  previous: "Previous",
  next: "Next",
  videos: "Videos",
  officialVideo: "Official video",
  chineseDub: "Chinese dub",
  englishAudio: "English audio",
  markWatched: "Mark as watched",
  watched: "Watched",
  slides: "Slides",
  slidesLabel: "Slides",
  copyOutline: "Copy outline",
  outlineCopied: "Outline copied",
  rawPdf: "Original PDF",
  outlineEmpty: "This lecture's deck has no per-page outline.",
  readings: "Readings & assignments",
  required: "Required",
  optional: "Optional",
  pages: "{{count}} pages",
  openInReading: "Open in Immersive Reading",
  openExternal: "Open link",
  notInReading: "Not in Reading yet — opens the source PDF instead.",
  checks: "This lecture's checklist",
  checkVideo: "Watched the video",
  checkSlides: "Went through the slides",
  checkNotes: "Wrote notes",
  checkRepo: "From the course repo",
  nativeLoop: "DeepTutor study loop",
  nativeLoopHint: "Everything this lecture generated lives here.",
  masteryTopic: "Mastery topic",
  practice: "Practice",
  practiceHint: "Practice draws from the whole Space's question bank.",
  notebook: "Notebook",
  chat: "Chat",
  missing: "not imported",
  concepts: "Key concepts",
  conceptJump: "Jump to slide",
  saveFailed: "That change could not be saved.",
  saved: "Saved",
  rating: "Rating",
  clearRating: "Clear rating",
};

const zh: CourseMapCopy = {
  courseMap: "课程地图",
  backToLearning: "个性化学习",
  backToCourseMap: "课程地图",
  subtitle: "一门课的全貌：讲次、幻灯片、论文，以及你自己的学习进度。",
  unconfigured: "这个空间还没有课程地图。",
  unconfiguredHint: "先运行 scripts/import_study_space_course_map.py 导入，再刷新本页。",
  loading: "正在加载课程…",
  loadFailed: "课程地图加载失败。",
  retry: "重试",
  lectureCount: "讲次",
  slidePages: "幻灯片页数",
  papers: "论文与作业",
  quizQuestions: "题目",
  doneCount: "{{done}} / {{total}} 已完成",
  filterAll: "全部",
  filterSlides: "有 Slides",
  filterActive: "进行中与卡点",
  filterDone: "已完成",
  filterNew: "未开始",
  noMatches: "没有讲次符合这个筛选。",
  otherModule: "其他讲次",
  badgeVideo: "视频",
  badgeSlides: "幻灯片",
  badgeReadings: "阅读",
  badgeQuiz: "题",
  badgeMastery: "掌握",
  status: { new: "未开始", doing: "进行中", done: "已完成", blocked: "卡点" },
  paperStatus: {
    unread: "未读",
    read: "读过",
    reread: "再看看",
    skip: "不需再读",
  },
  lecture: "讲",
  previous: "上一讲",
  next: "下一讲",
  videos: "视频区",
  officialVideo: "官方视频",
  chineseDub: "中文配音",
  englishAudio: "英文原声",
  markWatched: "标记看完",
  watched: "已看完",
  slides: "幻灯片",
  slidesLabel: "幻灯片",
  copyOutline: "复制大纲",
  outlineCopied: "已复制大纲",
  rawPdf: "原始 PDF",
  outlineEmpty: "这一讲的幻灯片没有逐页大纲。",
  readings: "本讲阅读资料与作业",
  required: "必读",
  optional: "选读",
  pages: "{{count}} 页",
  openInReading: "在沉浸阅读中打开",
  openExternal: "打开链接",
  notInReading: "尚未加入沉浸阅读，先打开原始 PDF。",
  checks: "本讲打卡",
  checkVideo: "看完视频",
  checkSlides: "过完 Slides",
  checkNotes: "整理笔记",
  checkRepo: "课程仓库清单",
  nativeLoop: "DeepTutor 原生学习闭环",
  nativeLoopHint: "这一讲产出的东西都在这里。",
  masteryTopic: "掌握路径",
  practice: "练习",
  practiceHint: "练习从整个空间的题库中抽题。",
  notebook: "笔记本",
  chat: "对话",
  missing: "未导入",
  concepts: "本讲核心概念",
  conceptJump: "跳到幻灯片",
  saveFailed: "这次修改没有保存成功。",
  saved: "已保存",
  rating: "评分",
  clearRating: "清除评分",
};

export function courseMapCopy(language: string): CourseMapCopy {
  return language.toLowerCase().startsWith("zh") ? zh : en;
}

/** 4200 → "1h 10m", 480 → "8m". */
export function formatDuration(seconds: number): string {
  if (!seconds) return "";
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.round((seconds % 3600) / 60);
  if (hours && minutes) return `${hours}h ${minutes}m`;
  if (hours) return `${hours}h`;
  return `${minutes}m`;
}

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{\{(\w+)\}\}/g, (match, key: string) =>
    key in values ? String(values[key]) : match,
  );
}
