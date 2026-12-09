import type { LectureStatus, PaperStatus } from "@/extensions/course-map/api";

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
  readingProgress: string;
  embedPdf: string;
  hidePdf: string;
  mdMissing: string;
  mdMissingHint: string;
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
  // -- concept graph (`/ext/course-map/concepts`) ------------------------------------ //
  conceptGraph: string;
  courseMapTab: string;
  lectureCountTab: string;
  conceptCountTab: string;
  conceptSubtitle: string;
  conceptEmpty: string;
  conceptEmptyHint: string;
  levels: [string, string, string, string];
  levelHints: [string, string, string, string];
  levelHeading: string;
  filterAllClusters: string;
  filterBlocked: string;
  searchConcepts: string;
  viewGraph: string;
  viewList: string;
  clearFilters: string;
  legendPre: string;
  legendVs: string;
  legendBlocked: string;
  zoomIn: string;
  zoomOut: string;
  zoomReset: string;
  selectionHint: string;
  definition: string;
  why: string;
  jumpPages: string;
  prerequisites: string;
  contrasts: string;
  unlockedConcepts: string;
  aiExplain: string;
  aiContrast: string;
  aiGuidedLecture: string;
  noMasteryTopic: string;
  conceptSearch: string;
  conceptLevelFilter: string;
  conceptTable: string;
  conceptMissingPage: string;
  saving: string;
  graphFocus: string;
  openConceptGraph: string;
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
  readingProgress: "Reading progress",
  embedPdf: "Embed the PDF",
  hidePdf: "Hide the PDF",
  mdMissing: "This course has not been exported to Markdown yet.",
  mdMissingHint:
    "Run scripts/course_md_export.py --space <space id>, then reload this page.",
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
  conceptGraph: "Concept Graph",
  courseMapTab: "Course map",
  lectureCountTab: "{{count}} lectures",
  conceptCountTab: "{{count}} concepts",
  conceptSubtitle:
    "{{concepts}} concepts in {{clusters}} clusters · solid lines are prerequisites, dashed lines are easily confused pairs",
  conceptEmpty: "This course has no concept graph yet.",
  conceptEmptyHint:
    "Re-run scripts/import_study_space_course_map.py to import the clusters and concepts.",
  levels: ["Not started", "Seen it", "Can explain", "Can use it"],
  levelHints: [
    "Never looked at it, or forgot it",
    "Read it, but cannot put it into words",
    "Can walk someone through it",
    "Can solve problems with it, or use it in a project",
  ],
  levelHeading: "My mastery",
  filterAllClusters: "All",
  filterBlocked: "Weak spots & blocked lectures",
  searchConcepts: "Filter concepts…",
  viewGraph: "Graph",
  viewList: "List",
  clearFilters: "Clear filters",
  legendPre: "Prerequisite",
  legendVs: "Easily confused",
  legendBlocked: "Blocked lecture",
  zoomIn: "Zoom in",
  zoomOut: "Zoom out",
  zoomReset: "Fit to width",
  selectionHint: "Pick a concept to see why it exists, where it lives, and what it contrasts with.",
  definition: "Definition",
  why: "Why it gets its own card",
  jumpPages: "Slide pages",
  prerequisites: "Prerequisites",
  contrasts: "Easily confused with",
  unlockedConcepts: "Unlocks",
  aiExplain: "Ask AI to explain",
  aiContrast: "AI contrast",
  aiGuidedLecture: "Guided learning for this lecture",
  noMasteryTopic: "No mastery topic imported for this lecture.",
  conceptSearch: "Search",
  conceptLevelFilter: "Mastery",
  conceptTable: "Concept",
  conceptMissingPage: "No slide page recorded",
  saving: "Saving…",
  graphFocus: "Focus in the concept graph",
  openConceptGraph: "Open the concept graph",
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
  readingProgress: "阅读进度",
  embedPdf: "内嵌预览 PDF",
  hidePdf: "收起 PDF",
  mdMissing: "这门课还没有导出 Markdown。",
  mdMissingHint: "先运行 scripts/course_md_export.py --space <空间 id>，再刷新本页。",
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
  conceptGraph: "概念图谱",
  courseMapTab: "课程地图",
  lectureCountTab: "{{count}} 讲",
  conceptCountTab: "{{count}} 个概念",
  conceptSubtitle:
    "{{concepts}} 个概念 · {{clusters}} 个簇 · 实线为前置关系，虚线为易混对照",
  conceptEmpty: "这门课还没有概念图谱数据。",
  conceptEmptyHint: "重新运行 scripts/import_study_space_course_map.py 以导入 cluster 与 concepts。",
  levels: ["未学", "见过", "能讲", "能用"],
  levelHints: ["还没碰过或已忘", "看过，但说不清", "能自己讲出来", "能做对题或用在项目里"],
  levelHeading: "我的掌握度",
  filterAllClusters: "全部",
  filterBlocked: "薄弱 / 卡点讲次",
  searchConcepts: "过滤概念…",
  viewGraph: "图谱视图",
  viewList: "表格列表",
  clearFilters: "清除筛选",
  legendPre: "前置依赖",
  legendVs: "易混对照",
  legendBlocked: "卡点讲次",
  zoomIn: "放大",
  zoomOut: "缩小",
  zoomReset: "适应宽度",
  selectionHint: "点一个概念，看它为什么值得单独记一张卡、在哪个讲次出现、容易和什么混。",
  definition: "定义",
  why: "为什么单独记一张卡",
  jumpPages: "幻灯片页码",
  prerequisites: "前置概念",
  contrasts: "容易混",
  unlockedConcepts: "以此为前提",
  aiExplain: "让 AI 讲解",
  aiContrast: "AI 对比",
  aiGuidedLecture: "本讲 AI 带学",
  noMasteryTopic: "这一讲还没有导入掌握主题。",
  conceptSearch: "搜索",
  conceptLevelFilter: "掌握度",
  conceptTable: "概念",
  conceptMissingPage: "没有记录幻灯片页码",
  saving: "正在保存…",
  graphFocus: "在概念图谱中定位",
  openConceptGraph: "打开概念图谱",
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
