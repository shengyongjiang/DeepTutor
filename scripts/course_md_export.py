#!/usr/bin/env python3
"""Render one Space's course map as Markdown files.

The Course Map extension used to hand-write its outline in TSX, so the only way
to read a course was to run DeepTutor. This turns the same ``course_map.json``
into plain Markdown under ``<course dir>/md/`` — index, one file per lecture and
a concept table — so the text opens in any editor, renders in the app, and can
be handed to a static site generator unchanged.

Output (relative links only, so the directory is portable)::

    md/
    ├── index.md            course outline: modules → lectures, counters, clusters
    ├── concepts.md         every concept: name, English, lecture, slide page
    └── lectures/NN.md      one lecture: video, deck, readings, concepts

Usage::

    # The running deployment: data root holds user/workspaces/<ws>/...
    python3 scripts/course_md_export.py --data-root data --space ws_2d0d...ad53
    python3 scripts/course_md_export.py --data-root data --all

    # A Space's own runtime home (single-user layout: <home>/data/user/workspace)
    python3 scripts/course_md_export.py --home /path/to/space/.deeptutor

``--out DIR`` writes the files somewhere else: the Markdown root itself for one
course, ``DIR/<slug>/`` per course with ``--all``.

The Markdown files are the course's prose: a re-run never overwrites an
existing file, so hand edits stay permanent. It only creates missing files
from the wiring plus whatever content the export already has, and removes a
``lectures/NN.md`` whose lecture left the map. Nothing outside the Markdown
directory is touched.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Iterable

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from deeptutor.services.course_map.content import (  # noqa: E402
    hydrate_course_document,
    is_split_document,
)

COURSE_MAP_FILENAME = "course_map.json"
MD_DIRNAME = "md"
MARKDOWN_LOCKS_FILENAME = ".locks.json"
LECTURE_FILE = re.compile(r"^\d{2}\.md$")
WORKSPACE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


# --------------------------------------------------------------------------- #
# formatting helpers
# --------------------------------------------------------------------------- #


def _cell(value: Any) -> str:
    """One table cell: no pipes, no line breaks, nothing that ends the row."""
    text = " ".join(str(value if value is not None else "").split())
    return text.replace("|", "\\|")


def _meta(value: Any) -> str:
    """Frontmatter value: JSON quoting keeps an empty string and 0 readable."""
    return json.dumps(value, ensure_ascii=False)


def frontmatter(fields: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        if isinstance(value, (list, tuple)):
            lines.append(f"{key}:")
            lines.extend(f"  - {_meta(item)}" for item in value)
        else:
            lines.append(f"{key}: {_meta(value)}")
    lines.append("---")
    return "\n".join(lines)


def write_if_changed(path: Path, text: str) -> bool:
    """Write *path* only when the body differs, so a re-run keeps mtimes."""
    body = text if text.endswith("\n") else f"{text}\n"
    try:
        if path.read_text(encoding="utf-8") == body:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return True


# --------------------------------------------------------------------------- #
# the course document
# --------------------------------------------------------------------------- #


class Course:
    """A read-only view over one ``course_map.json`` with the counters the
    Markdown needs. Every collection is normalised here so the renderers below
    stay free of ``.get(...) or []`` noise."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document
        self.slug = str(document.get("slug") or "course")
        self.name = str(document.get("name") or self.slug)
        self.title = str(document.get("title") or "")
        self.semester = str(document.get("semester") or "")
        self.course_url = str(document.get("course_url") or "")
        self.updated_at = str(document.get("updated_at") or "")
        self.lectures: list[dict[str, Any]] = [
            row for row in document.get("lectures") or [] if isinstance(row, dict)
        ]
        self.by_number = {int(row.get("n") or 0): row for row in self.lectures}
        self.modules: list[dict[str, Any]] = [
            row for row in document.get("modules") or [] if isinstance(row, dict)
        ]
        self.clusters: dict[str, dict[str, Any]] = {
            str(key): value
            for key, value in (document.get("clusters") or {}).items()
            if isinstance(value, dict)
        }
        self.concepts: list[dict[str, Any]] = [
            row for row in document.get("concepts") or [] if isinstance(row, dict)
        ]
        self.concepts_by_lecture: dict[int, list[dict[str, Any]]] = {}
        for concept in self.concepts:
            self.concepts_by_lecture.setdefault(int(concept.get("lecture") or 0), []).append(
                concept
            )
        self.concept_names = {
            str(row.get("id")): str(row.get("zh") or row.get("en") or row.get("name") or "")
            for row in self.concepts
        }

    # -- counters ---------------------------------------------------------

    @property
    def slide_pages(self) -> int:
        return sum(int((row.get("slides") or {}).get("pages") or 0) for row in self.lectures)

    @property
    def readings(self) -> int:
        return sum(len(row.get("readings") or []) for row in self.lectures)

    @property
    def video_count(self) -> int:
        return sum(1 for row in self.lectures if (row.get("videos") or {}).get("youtube"))

    def lecture_readings(self, lecture: dict[str, Any]) -> list[dict[str, Any]]:
        return [row for row in lecture.get("readings") or [] if isinstance(row, dict)]

    def lecture_concepts(self, number: int) -> list[dict[str, Any]]:
        return sorted(
            self.concepts_by_lecture.get(number, []),
            key=lambda row: (int(row.get("page") or 0), str(row.get("id") or "")),
        )

    def module_lectures(self, module: dict[str, Any]) -> list[dict[str, Any]]:
        rows = [self.by_number.get(int(n)) for n in module.get("lectures") or []]
        return [row for row in rows if row is not None]

    def ordered_clusters(self) -> Iterable[tuple[str, dict[str, Any]]]:
        return sorted(
            self.clusters.items(),
            key=lambda item: (int(item[1].get("order") or 0), item[0]),
        )

    def cluster_concepts(self, cluster_id: str) -> list[dict[str, Any]]:
        rows = [row for row in self.concepts if str(row.get("cluster") or "") == cluster_id]
        return sorted(
            rows, key=lambda row: (int(row.get("lecture") or 0), int(row.get("page") or 0))
        )

    def cluster_lectures(self, cluster_id: str) -> str:
        numbers = sorted(
            {int(row.get("lecture") or 0) for row in self.cluster_concepts(cluster_id)} - {0}
        )
        return _lecture_range(numbers)

    def _unplaced_lectures(self) -> list[dict[str, Any]]:
        placed = {int(n) for module in self.modules for n in module.get("lectures") or []}
        return [row for row in self.lectures if int(row.get("n") or 0) not in placed]


def _lecture_range(numbers: list[int]) -> str:
    """``[1,2,3,5]`` → ``L01–L03, L05`` — a readable span, not a list of ids."""
    if not numbers:
        return "—"
    spans: list[str] = []
    start = previous = numbers[0]
    for number in numbers[1:]:
        if number == previous + 1:
            previous = number
            continue
        spans.append(_span(start, previous))
        start = previous = number
    spans.append(_span(start, previous))
    return ", ".join(spans)


def _span(start: int, end: int) -> str:
    if start == end:
        return f"L{start:02d}"
    return f"L{start:02d}–L{end:02d}"


def _concept_pages(concept: dict[str, Any]) -> list[int]:
    """Accept both plain page numbers and the source bundle's ``[{p, score}]``."""
    out: list[int] = []
    for row in concept.get("pages") or []:
        page = row.get("p") if isinstance(row, dict) else row
        if isinstance(page, bool) or not isinstance(page, int):
            continue
        if page > 0 and page not in out:
            out.append(page)
    if not out and concept.get("page"):
        try:
            page = int(concept["page"])
        except (TypeError, ValueError):
            page = 0
        if page > 0:
            out.append(page)
    return out


def _page_link(url: str, page: int, label: str) -> str:
    """A deck page, linked into the original PDF when the course has a URL."""
    if not url:
        return label
    base = url.split("#", 1)[0]
    return f"[{label}]({base}#page={page})"


# --------------------------------------------------------------------------- #
# index.md — the outline
# --------------------------------------------------------------------------- #


def render_index(course: Course) -> str:
    out: list[str] = [
        frontmatter(
            {
                "title": course.name,
                "subtitle": course.title,
                "slug": course.slug,
                "semester": course.semester,
                "course_url": course.course_url,
                "updated": course.updated_at,
                "lectures": len(course.lectures),
                "slide_pages": course.slide_pages,
                "readings": course.readings,
                "concepts": len(course.concepts),
                "modules": len(course.modules),
            }
        ),
        "",
        f"# {course.name}",
        "",
    ]
    if course.title:
        out += [f"> {course.title}", ""]
    if course.semester or course.course_url:
        meta = [course.semester] if course.semester else []
        if course.course_url:
            meta.append(f"官网 <{course.course_url}>")
        out += [" · ".join(meta), ""]
    out += [
        f"**{len(course.lectures)} 讲** · **{course.slide_pages} 页幻灯片** · "
        f"**{course.readings} 份阅读** · **{len(course.concepts)} 个概念** · "
        f"**{course.video_count} 讲有录像**",
        "",
        "## 模块总览",
        "",
        "| # | 模块 | 讲次 | 幻灯片 | 阅读 | 概念 |",
        "|---|---|---|---|---|---|",
    ]
    for position, module in enumerate(course.modules, start=1):
        rows = course.module_lectures(module)
        numbers = [int(row.get("n") or 0) for row in rows]
        out.append(
            "| {position} | {name} | {span} | {pages} | {readings} | {concepts} |".format(
                position=position,
                name=_cell(module.get("name") or module.get("id") or ""),
                span=_lecture_range(numbers),
                pages=sum(int((row.get("slides") or {}).get("pages") or 0) for row in rows),
                readings=sum(len(course.lecture_readings(row)) for row in rows),
                concepts=sum(len(course.lecture_concepts(number)) for number in numbers),
            )
        )
    out.append("")

    out += ["## 课程大纲", ""]
    for position, module in enumerate(course.modules, start=1):
        rows = course.module_lectures(module)
        if not rows:
            continue
        out += [f"### {position} · {module.get('name') or module.get('id') or ''}", ""]
        if module.get("name_en"):
            out += [f"*{module['name_en']}*", ""]
        numbers = [int(row.get("n") or 0) for row in rows]
        out += [
            f"{len(rows)} 讲 · "
            f"{sum(int((row.get('slides') or {}).get('pages') or 0) for row in rows)} 页幻灯片 · "
            f"{sum(len(course.lecture_readings(row)) for row in rows)} 份阅读 · "
            f"{sum(len(course.lecture_concepts(number)) for number in numbers)} 个概念",
            "",
            "| # | 讲次 | 日期 | 幻灯片 | 阅读 | 概念 |",
            "|---|---|---|---|---|---|",
        ]
        for row in rows:
            number = int(row.get("n") or 0)
            pages = int((row.get("slides") or {}).get("pages") or 0)
            out.append(
                "| {n} | [{title}](lectures/{n:02d}.md) | {date} | {pages} | {readings} | {concepts} |".format(
                    n=number,
                    title=_cell(row.get("zh") or row.get("title") or f"Lecture {number}"),
                    date=_cell(row.get("date") or ""),
                    pages=f"{pages}p" if pages else "—",
                    readings=len(course.lecture_readings(row)),
                    concepts=len(course.lecture_concepts(number)),
                )
            )
        out.append("")

    unplaced = course._unplaced_lectures()
    if unplaced:
        out += [
            "### 其他讲次",
            "",
            "| # | 讲次 | 日期 | 幻灯片 | 阅读 | 概念 |",
            "|---|---|---|---|---|---|",
        ]
        for row in unplaced:
            number = int(row.get("n") or 0)
            pages = int((row.get("slides") or {}).get("pages") or 0)
            out.append(
                "| {n} | [{title}](lectures/{n:02d}.md) | {date} | {pages} | {readings} | {concepts} |".format(
                    n=number,
                    title=_cell(row.get("zh") or row.get("title") or f"Lecture {number}"),
                    date=_cell(row.get("date") or ""),
                    pages=f"{pages}p" if pages else "—",
                    readings=len(course.lecture_readings(row)),
                    concepts=len(course.lecture_concepts(number)),
                )
            )
        out.append("")

    if course.clusters:
        out += [
            "## 概念簇",
            "",
            "| 概念簇 | English | 概念 | 讲次 |",
            "|---|---|---|---|",
        ]
        for cluster_id, cluster in course.ordered_clusters():
            rows = course.cluster_concepts(cluster_id)
            if not rows:
                continue
            out.append(
                "| {zh} | {en} | {count} | {spread} |".format(
                    zh=_cell(cluster.get("zh") or cluster_id),
                    en=_cell(cluster.get("en") or ""),
                    count=len(rows),
                    spread=course.cluster_lectures(cluster_id),
                )
            )
        out += ["", "完整概念表见 [concepts.md](concepts.md)。", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# lectures/NN.md
# --------------------------------------------------------------------------- #


def render_lecture(course: Course, lecture: dict[str, Any]) -> str:
    number = int(lecture.get("n") or 0)
    slides = lecture.get("slides") or {}
    videos = lecture.get("videos") or {}
    readings = course.lecture_readings(lecture)
    concepts = course.lecture_concepts(number)
    title = str(lecture.get("zh") or lecture.get("title") or f"Lecture {number}")
    pages = int(slides.get("pages") or 0)
    deck_label = str(slides.get("label") or f"Lecture {number:02d} slides")
    checks = [row for row in lecture.get("checks") or [] if isinstance(row, dict)]

    out: list[str] = [
        frontmatter(
            {
                "title": f"L{number:02d} · {title}",
                "title_en": str(lecture.get("title") or ""),
                "course": course.name,
                "slug": course.slug,
                "lecture": number,
                "module": str(lecture.get("module") or ""),
                "date": str(lecture.get("date") or ""),
                "slides_pages": pages,
                "readings": len(readings),
                "concepts": len(concepts),
                "quiz": int(lecture.get("quiz_count") or 0),
            }
        ),
        "",
        f"# L{number:02d} · {title}",
        "",
    ]
    if lecture.get("title"):
        out += [f"> {lecture['title']}", ""]
    meta = [str(part) for part in (lecture.get("module"), lecture.get("date")) if part]
    if meta:
        out += [" · ".join(meta), ""]

    numbers = sorted(course.by_number)
    previous = max([n for n in numbers if n < number], default=0)
    following = min([n for n in numbers if n > number], default=0)
    nav = ["[← 课程大纲](../index.md)"]
    if previous:
        nav.append(f"[上一讲 L{previous:02d}]({previous:02d}.md)")
    if following:
        nav.append(f"[下一讲 L{following:02d}]({following:02d}.md)")
    out += [" · ".join(nav), ""]

    # -- checks -------------------------------------------------------------
    if checks:
        out += ["## 学习检查", ""]
        for row in checks:
            mark = "x" if row.get("done") else " "
            out.append(f"- [{mark}] {row.get('label') or row.get('id') or ''}")
        out.append("")

    # -- overview -----------------------------------------------------------
    out += ["## 本讲概览", "", "| 项目 | 内容 |", "|---|---|"]
    if slides:
        deck_link = (
            f"[{_cell(deck_label)}]({slides['url']})" if slides.get("url") else _cell(deck_label)
        )
        out.append(f"| 幻灯片 | {deck_link}{f' · {pages} 页' if pages else ''} |")
    else:
        out.append("| 幻灯片 | — |")
    required = sum(1 for row in readings if row.get("required"))
    out.append(f"| 阅读 | {len(readings)} 份（必读 {required}） |" if readings else "| 阅读 | — |")
    out.append(f"| 概念 | {len(concepts)} 个 |" if concepts else "| 概念 | — |")
    if videos.get("youtube") or videos.get("zh") or videos.get("en"):
        sources = []
        if videos.get("youtube"):
            sources.append("官方录像")
        if videos.get("zh"):
            sources.append(str(videos["zh"].get("label") or "中文配音"))
        if videos.get("en"):
            sources.append(str(videos["en"].get("label") or "英文录音"))
        out.append(f"| 视频 | {' / '.join(sources)} |")
    else:
        out.append("| 视频 | — |")
    if lecture.get("quiz_count"):
        out.append(f"| 自测题 | {int(lecture['quiz_count'])} 道 |")
    if checks:
        out.append(f"| 学习检查 | {len(checks)} 项 |")
    out.append("")

    # -- video --------------------------------------------------------------
    if videos:
        out += ["## 视频", ""]
        if videos.get("youtube"):
            label = str(videos.get("youtube_title") or "官方录像")
            edition = str(videos.get("youtube_edition") or "")
            out.append(
                f"- **官方录像**{f'（{edition}）' if edition else ''}：[{label}]({videos['youtube']})"
            )
        for key in ("zh", "en"):
            track = videos.get(key)
            if isinstance(track, dict) and track.get("url"):
                label = str(track.get("label") or key)
                out.append(f"- **{label}**：[{track.get('title') or label}]({track['url']})")
        out.append("")
        if videos.get("match_note"):
            out += [f"> {videos['match_note']}", ""]

    # -- slides -------------------------------------------------------------
    if slides:
        count = f" · {pages} 页" if pages else ""
        out += ["## 幻灯片", "", f"**{deck_label}**{count}", ""]
        if slides.get("url"):
            out.append(f"- [在线打开 / 下载 PDF]({slides['url']})")
        if slides.get("path"):
            out.append(f"- 本地文件：`{Path(str(slides['path'])).name}`")
        out.append("")

    # -- readings -----------------------------------------------------------
    out += ["## 阅读", ""]
    if readings:
        out += ["| 必读 | 材料 | 类型 | 页数 | 链接 |", "|---|---|---|---|---|"]
        for row in readings:
            url = str(row.get("url") or "")
            path = str(row.get("path") or "")
            if url:
                link = f"<{url}>"
            elif path:
                link = f"`{Path(path).name}`"
            else:
                link = "—"
            out.append(
                "| {required} | {label} | {kind} | {pages} | {link} |".format(
                    required="✓" if row.get("required") else "",
                    label=_cell(row.get("label") or row.get("id") or ""),
                    kind=_cell(row.get("type") or ""),
                    pages=_cell(row.get("pages") or "—"),
                    link=link,
                )
            )
        out.append("")
    else:
        out += ["本讲没有指定阅读。", ""]

    # -- concepts -----------------------------------------------------------
    out += ["## 本讲概念", ""]
    if concepts:
        out += [
            f"共 {len(concepts)} 个，完整概念表见 [concepts.md](../concepts.md)。",
            "",
        ]
        for concept in concepts:
            heading = str(concept.get("zh") or concept.get("name") or concept.get("id") or "")
            out += [f"### {heading}", ""]
            english = str(concept.get("en") or "")
            cluster = str(concept.get("cluster_zh") or "")
            pages_list = _concept_pages(concept)
            where = "、".join(
                _page_link(str(slides.get("url") or ""), page, f"p.{page}") for page in pages_list
            )
            meta_line = " · ".join(part for part in (english, cluster) if part)
            if meta_line:
                out += [f"*{meta_line}*", ""]
            if where:
                out += [f"幻灯片：{where}", ""]
            if concept.get("definition"):
                out += [str(concept["definition"]), ""]
            if concept.get("why"):
                out += [f"**为什么重要**：{concept['why']}", ""]
            relations = []
            links = [
                f"前置 {course.concept_names[other]}"
                for other in concept.get("pre") or []
                if other in course.concept_names
            ]
            if links:
                relations.append("、".join(links))
            links = [
                f"易混 {course.concept_names[other]}"
                for other in concept.get("vs") or []
                if other in course.concept_names
            ]
            if links:
                relations.append("、".join(links))
            if relations:
                out += ["**关系**：" + " · ".join(relations), ""]
    else:
        out += ["本讲没有登记概念。", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# concepts.md
# --------------------------------------------------------------------------- #


def render_concepts(course: Course) -> str:
    out = [
        frontmatter(
            {
                "title": f"{course.name} · 概念表",
                "slug": course.slug,
                "concepts": len(course.concepts),
            }
        ),
        "",
        f"# {course.name} · 概念表",
        "",
        "[← 课程大纲](index.md)",
        "",
        f"共 {len(course.concepts)} 个概念，按概念簇分组；页码是幻灯片页码。",
        "",
    ]
    for cluster_id, cluster in course.ordered_clusters():
        rows = course.cluster_concepts(cluster_id)
        if not rows:
            continue
        out += [
            f"## {cluster.get('zh') or cluster_id}"
            + (f" · {cluster['en']}" if cluster.get("en") else ""),
            "",
        ]
        out += ["| 概念 | English | 讲次 | 页码 |", "|---|---|---|---|"]
        for concept in rows:
            number = int(concept.get("lecture") or 0)
            page_values = _concept_pages(concept)
            pages = "、".join(str(page) for page in page_values) or "—"
            out.append(
                "| {zh} | {en} | {lecture} | {pages} |".format(
                    zh=_cell(concept.get("zh") or concept.get("name") or concept.get("id") or ""),
                    en=_cell(concept.get("en") or ""),
                    lecture=f"[L{number:02d}](lectures/{number:02d}.md)" if number else "—",
                    pages=_cell(pages),
                )
            )
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# writing one course
# --------------------------------------------------------------------------- #


def read_locks(destination: Path) -> dict[str, dict[str, Any]]:
    """Lock entries stored beside the Markdown export, tolerating bad JSON."""
    try:
        data = json.loads((destination / MARKDOWN_LOCKS_FILENAME).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    wrapped = data.get("files")
    source = wrapped if isinstance(wrapped, dict) else data
    return {
        str(key): value
        for key, value in source.items()
        if isinstance(value, dict) and str(key).endswith(".md")
    }


def is_locked(locks: dict[str, dict[str, Any]], relative: str) -> bool:
    entry = locks.get(relative)
    return bool(entry and entry.get("locked"))


def render_course(course: Course, destination: Path) -> dict[str, Any]:
    """Create missing Markdown files for one course, never overwriting prose."""
    written = 0
    changed = 0
    retained = 0
    expected: set[Path] = set()
    locks = read_locks(destination)
    skipped: list[str] = []

    entries: list[tuple[str, str]] = [
        ("index.md", render_index(course)),
        ("concepts.md", render_concepts(course) if course.concepts else ""),
    ]
    for lecture in course.lectures:
        number = int(lecture.get("n") or 0)
        if not number:
            continue
        entries.append(
            (f"lectures/{number:02d}.md", render_lecture(course, lecture))
        )

    for relative, text in entries:
        if not text:
            continue
        target = destination / relative
        expected.add(target)
        written += 1
        exists = target.exists()
        if exists:
            retained += 1
        if is_locked(locks, relative):
            skipped.append(relative)
            continue
        if exists:
            # Existing Markdown is the hand-edited source of truth; only a
            # missing page is generated from the wiring and available content.
            continue
        changed += int(write_if_changed(target, text))

    # A lecture that left the map must not keep a stale page next to the new
    # ones; only the numbered files this generator owns are removed.
    removed = 0
    for stale in sorted((destination / "lectures").glob("*.md")):
        if LECTURE_FILE.match(stale.name) and stale not in expected:
            relative = stale.relative_to(destination).as_posix()
            if is_locked(locks, relative):
                skipped.append(relative)
                continue
            stale.unlink()
            removed += 1

    report: dict[str, Any] = {
        "files": written,
        "changed": changed,
        "removed": removed,
        "retained": retained,
    }
    if skipped:
        report["skipped"] = skipped
    return report


def course_dir_from_home(home: Path) -> Path:
    """``<DEEPTUTOR_HOME>/data/user/workspace/courses`` — the app's own layout."""
    return home / "data" / "user" / "workspace" / "courses"


def space_home(data_root: Path, space: str) -> Path:
    """A Space's private runtime home under a deployment's data root."""
    if not WORKSPACE_ID.match(space):
        raise ValueError(f"not a Space id: {space!r}")
    return data_root / "user" / "workspaces" / space / ".deeptutor"


def iter_space_homes(data_root: Path) -> Iterable[Path]:
    root = data_root / "user" / "workspaces"
    if not root.is_dir():
        return
    for entry in sorted(root.iterdir()):
        home = entry / ".deeptutor"
        if (course_dir_from_home(home) / COURSE_MAP_FILENAME).is_file():
            yield home


def load_course(directory: Path) -> Course:
    document = json.loads((directory / COURSE_MAP_FILENAME).read_text(encoding="utf-8"))
    if is_split_document(document):
        document = hydrate_course_document(document, directory / MD_DIRNAME)
    return Course(document)


def default_data_root() -> Path:
    override = os.environ.get("DEEPTUTOR_DATA_ROOT")
    if override:
        return Path(override).expanduser()
    return Path("data")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render a Space's course map as Markdown.",
    )
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--space", help="Space id, resolved under --data-root")
    scope.add_argument("--home", help="a Space's DEEPTUTOR_HOME directory")
    scope.add_argument("--all", action="store_true", help="every Space under --data-root")
    parser.add_argument(
        "--data-root",
        default=None,
        help="deployment data root holding user/workspaces (default: $DEEPTUTOR_DATA_ROOT or ./data)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="write elsewhere: the Markdown root for one course, <out>/<slug> with --all",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_root = Path(args.data_root).expanduser() if args.data_root else default_data_root()
    if args.data_root is None:
        data_root = data_root.resolve()

    if args.space or args.all:
        if not data_root.is_dir():
            print(f"error: data root not found: {data_root}", file=sys.stderr)
            return 2

    if args.home:
        homes = [Path(args.home).expanduser()]
    elif args.space:
        homes = [space_home(data_root, args.space)]
    else:
        homes = list(iter_space_homes(data_root))

    if not homes:
        print("error: no Space under this data root has a course map", file=sys.stderr)
        return 1

    failures = 0
    skipped_files: list[str] = []
    for home in homes:
        directory = course_dir_from_home(home)
        if not (directory / COURSE_MAP_FILENAME).is_file():
            print(f"skip {home}: no {COURSE_MAP_FILENAME}", file=sys.stderr)
            failures += 1
            continue
        course = load_course(directory)
        if args.out:
            base = Path(args.out).expanduser()
            destination = base / course.slug if args.all else base
        else:
            destination = directory / MD_DIRNAME
        report = render_course(course, destination)
        skipped_files.extend(f"{course.slug}/{rel}" for rel in report.get("skipped", []))
        print(
            f"{course.slug}: {report['files']} files "
            f"({report['changed']} written, {report['removed']} removed, "
            f"保留 {report['retained']} 个已有正文文件) → {destination}"
        )
    if skipped_files:
        print(f"跳过 {len(skipped_files)} 个已锁定文件：" + "、".join(skipped_files))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
