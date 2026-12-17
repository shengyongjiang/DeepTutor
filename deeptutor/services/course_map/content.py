"""Split a course map into wiring (JSON) and content (Markdown).

``course_map.json`` carries the wiring a page cannot derive — ids, PDF paths
and page counts, the per-page outline, concept graph edges — while the prose
(titles, reading lists, concept names and definitions) lives in ``courses/md/``.
Documents written before the split still carry both halves; they keep reading
exactly as before, and only an explicit migration rewrites them.

This module owns the Markdown parser that turns an export back into the content
fields the API needs. It is intentionally dependency-free so both the API and
the scripts can use it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import copy
import json
from pathlib import Path
import re
from typing import Any

CONTENT_SCHEMA_VERSION = 2

COURSE_CONTENT_KEYS = ("name", "title", "semester", "course_url", "updated_at")
LECTURE_CONTENT_KEYS = ("title", "zh", "module", "date")
SLIDES_CONTENT_KEYS = ("label",)
READING_CONTENT_KEYS = ("label", "type", "url")
CONCEPT_CONTENT_KEYS = ("name", "zh", "en", "cluster_zh", "definition", "why")
CHECK_CONTENT_KEYS = ("label",)

_FRONTMATTER_KEY = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")
_HEADING = re.compile(r"^##\s+(.+?)\s*$")
_SUBHEADING = re.compile(r"^###\s+(.+?)\s*$")
_LECTURE_TITLE = re.compile(r"^L\d+\s*·\s*(.*)$")
_DECK_LABEL = re.compile(r"^\*\*(.+?)\*\*(?:\s*·\s*\d+\s*页)?$")
_CHECK_LINE = re.compile(r"^- \[([ xX])\]\s*(.*)$")
_READING_ROW = re.compile(r"^\|(.+)\|\s*$")


@dataclass
class ParsedConcept:
    zh: str = ""
    en: str = ""
    cluster_zh: str = ""
    definition: str = ""
    why: str = ""
    cluster_heading: str = ""


@dataclass
class ParsedReading:
    required: bool = False
    label: str = ""
    kind: str = ""
    pages: int | None = None
    url: str = ""
    path: str = ""


@dataclass
class ParsedCheck:
    label: str = ""
    done: bool = False


@dataclass
class ParsedLecture:
    title: str = ""
    zh: str = ""
    module: str = ""
    date: str = ""
    slides_label: str = ""
    readings: list[ParsedReading] = field(default_factory=list)
    concepts: list[ParsedConcept] = field(default_factory=list)
    checks: list[ParsedCheck] = field(default_factory=list)


@dataclass
class ParsedIndex:
    name: str = ""
    title: str = ""
    semester: str = ""
    course_url: str = ""
    updated_at: str = ""
    lecture_titles: dict[int, tuple[str, str]] = field(default_factory=dict)


@dataclass
class ParsedConceptsTable:
    rows: list[tuple[str, ParsedConcept]] = field(default_factory=list)


@dataclass
class ParsedMarkdown:
    index: ParsedIndex = field(default_factory=ParsedIndex)
    lectures: dict[int, ParsedLecture] = field(default_factory=dict)
    concepts_table: ParsedConceptsTable = field(default_factory=ParsedConceptsTable)


def is_split_document(document: dict[str, Any]) -> bool:
    """Whether *document* is the slim, Markdown-content format."""
    if not isinstance(document, dict):
        return False
    try:
        version = int(document.get("schema_version") or 1)
    except (TypeError, ValueError):
        version = 1
    if version >= CONTENT_SCHEMA_VERSION:
        return True
    lectures = [row for row in document.get("lectures") or [] if isinstance(row, dict)]
    concepts = [row for row in document.get("concepts") or [] if isinstance(row, dict)]
    if any(any(key in row for key in ("title", "zh")) for row in lectures):
        return False
    if any(any(key in row for key in CONCEPT_CONTENT_KEYS) for row in concepts):
        return False
    return bool(lectures)


def _parse_frontmatter(lines: list[str]) -> tuple[dict[str, Any], int]:
    if not lines or lines[0].strip() != "---":
        return {}, 0
    values: dict[str, Any] = {}
    end = 0
    for index in range(1, len(lines)):
        line = lines[index]
        if line.strip() == "---":
            end = index + 1
            break
        match = _FRONTMATTER_KEY.match(line)
        if not match:
            continue
        key, raw = match.group(1), match.group(2).strip()
        if raw == "":
            values[key] = []
            continue
        try:
            values[key] = json.loads(raw)
        except ValueError:
            values[key] = raw.strip('"')
    return values, end


def _split_row(line: str) -> list[str]:
    """Split one Markdown table row on unescaped pipes."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for char in text:
        if escaped:
            current.append(char)
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == "|":
            cells.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    if escaped:
        current.append("\\")
    cells.append("".join(current).strip())
    return cells


def _section(lines: list[str], heading: str) -> list[str]:
    """Body lines under ``## heading`` until the next level-2 heading."""
    out: list[str] = []
    inside = False
    for line in lines:
        match = _HEADING.match(line)
        if match:
            if inside:
                break
            inside = match.group(1).strip() == heading
            continue
        if inside:
            out.append(line)
    return out


def _parse_readings(lines: list[str]) -> list[ParsedReading]:
    rows: list[ParsedReading] = []
    for line in _section(lines, "阅读"):
        if not line.lstrip().startswith("|"):
            continue
        cells = _split_row(line)
        if (
            len(cells) < 5
            or cells[0] in ("必读", "---")
            or (cells[0] and set(cells[0]) <= {"-", ":"})
        ):
            continue
        required = cells[0].strip().lower() in ("✓", "x", "yes", "true")
        label, kind, pages_text, link = cells[1], cells[2], cells[3], cells[4]
        pages: int | None = None
        if pages_text.isdigit():
            pages = int(pages_text)
        url = ""
        path = ""
        if link.startswith("<") and link.endswith(">"):
            url = link[1:-1].strip()
        elif link.startswith("`") and link.endswith("`"):
            path = link[1:-1].strip()
        rows.append(
            ParsedReading(
                required=required,
                label=label,
                kind=kind,
                pages=pages,
                url=url,
                path=path,
            )
        )
    return rows


def _parse_concepts_section(lines: list[str]) -> list[ParsedConcept]:
    body = _section(lines, "本讲概念")
    if not body or any("本讲没有登记概念" in line for line in body):
        return []
    chunks: list[tuple[str, list[str]]] = []
    heading = ""
    chunk: list[str] = []
    for line in body:
        match = _SUBHEADING.match(line)
        if match:
            if heading:
                chunks.append((heading, chunk))
            heading = match.group(1).strip()
            chunk = []
            continue
        if heading:
            chunk.append(line)
    if heading:
        chunks.append((heading, chunk))

    concepts: list[ParsedConcept] = []
    for heading, chunk in chunks:
        parsed = ParsedConcept(zh=heading)
        definition_lines: list[str] = []
        for raw in chunk:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("幻灯片："):
                continue
            if line.startswith("**为什么重要**："):
                parsed.why = line.split("：", 1)[1].strip()
                continue
            if line.startswith("**关系**："):
                continue
            if line.startswith("*") and line.endswith("*") and not line.startswith("**"):
                inner = line.strip("*").strip()
                if inner:
                    if " · " in inner:
                        first, second = inner.split(" · ", 1)
                        parsed.en = first.strip()
                        parsed.cluster_zh = second.strip()
                    else:
                        parsed.en = inner
                continue
            definition_lines.append(line)
        parsed.definition = "\n".join(definition_lines).strip()
        concepts.append(parsed)
    return concepts


def _parse_checks(lines: list[str]) -> list[ParsedCheck]:
    checks: list[ParsedCheck] = []
    for line in _section(lines, "学习检查"):
        match = _CHECK_LINE.match(line.strip())
        if match:
            checks.append(ParsedCheck(label=match.group(2).strip(), done=match.group(1).lower() == "x"))
    return checks


def parse_lecture_markdown(text: str, number: int) -> ParsedLecture:
    lines = text.splitlines()
    meta, start = _parse_frontmatter(lines)
    body = lines[start:]
    parsed = ParsedLecture(
        title=str(meta.get("title_en") or ""),
        module=str(meta.get("module") or ""),
        date=str(meta.get("date") or ""),
    )
    raw_title = str(meta.get("title") or "")
    if raw_title:
        match = _LECTURE_TITLE.match(raw_title)
        parsed.zh = (match.group(1) if match else raw_title).strip()
    for line in body:
        if line.startswith("# "):
            heading = line[2:].strip()
            match = _LECTURE_TITLE.match(heading)
            if match and not parsed.zh:
                parsed.zh = match.group(1).strip()
            break
    if not parsed.title:
        for line in body:
            if line.startswith("> "):
                parsed.title = line[2:].strip()
                break

    for line in _section(body, "幻灯片"):
        match = _DECK_LABEL.match(line.strip())
        if match:
            parsed.slides_label = match.group(1).strip()
            break
    parsed.readings = _parse_readings(body)
    parsed.concepts = _parse_concepts_section(body)
    parsed.checks = _parse_checks(body)
    return parsed


def parse_index_markdown(text: str) -> ParsedIndex:
    lines = text.splitlines()
    meta, start = _parse_frontmatter(lines)
    parsed = ParsedIndex(
        name=str(meta.get("title") or ""),
        title=str(meta.get("subtitle") or ""),
        semester=str(meta.get("semester") or ""),
        course_url=str(meta.get("course_url") or ""),
        updated_at=str(meta.get("updated") or ""),
    )
    body = lines[start:]
    in_outline = False
    for line in body:
        if line.startswith("## "):
            in_outline = line[2:].strip() == "课程大纲"
            continue
        if not in_outline or not line.lstrip().startswith("|"):
            continue
        cells = _split_row(line)
        if len(cells) < 5:
            continue
        number_text, title_cell, date_cell = cells[0], cells[1], cells[2]
        if not number_text.isdigit():
            continue
        match = re.match(r"^\[(.+?)\]\(lectures/\d+\.md\)$", title_cell)
        title = match.group(1) if match else title_cell
        parsed.lecture_titles[int(number_text)] = (title, date_cell)
    return parsed


def parse_concepts_markdown(text: str) -> ParsedConceptsTable:
    lines = text.splitlines()
    _meta, start = _parse_frontmatter(lines)
    parsed = ParsedConceptsTable()
    cluster_heading = ""
    for line in lines[start:]:
        match = _HEADING.match(line)
        if match:
            cluster_heading = match.group(1).strip()
            continue
        if not cluster_heading or not line.lstrip().startswith("|"):
            continue
        cells = _split_row(line)
        if (
            len(cells) < 4
            or cells[0] in ("概念", "---")
            or (cells[0] and set(cells[0]) <= {"-", ":"})
        ):
            continue
        concept = ParsedConcept(
            zh=cells[0],
            en=cells[1],
            cluster_heading=cluster_heading,
        )
        parsed.rows.append((cluster_heading, concept))
    return parsed


def parse_markdown_dir(md_dir: Path) -> ParsedMarkdown:
    parsed = ParsedMarkdown()
    index_path = md_dir / "index.md"
    if index_path.is_file():
        try:
            parsed.index = parse_index_markdown(index_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            pass
    concepts_path = md_dir / "concepts.md"
    if concepts_path.is_file():
        try:
            parsed.concepts_table = parse_concepts_markdown(
                concepts_path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeDecodeError):
            pass
    lectures_dir = md_dir / "lectures"
    if lectures_dir.is_dir():
        for path in sorted(lectures_dir.glob("*.md")):
            if not path.stem.isdigit():
                continue
            try:
                parsed.lectures[int(path.stem)] = parse_lecture_markdown(
                    path.read_text(encoding="utf-8"), int(path.stem)
                )
            except (OSError, UnicodeDecodeError):
                continue
    return parsed


def _concept_meta(
    concept: dict[str, Any], parsed: ParsedConcept, clusters: dict[str, Any]
) -> tuple[str, str]:
    en = parsed.en
    cluster_zh = parsed.cluster_zh
    cluster_id = str(concept.get("cluster") or "")
    cluster = clusters.get(cluster_id) if isinstance(clusters, dict) else None
    known_zh = str(cluster.get("zh") or "") if isinstance(cluster, dict) else ""
    if known_zh:
        if cluster_zh == known_zh and not en:
            # The italic line held only the cluster name; the concept has no English.
            cluster_zh = known_zh
        elif not cluster_zh:
            if en == known_zh:
                en = ""
            cluster_zh = known_zh
    if not cluster_zh:
        cluster_zh = str(concept.get("cluster_zh") or "")
    return en, cluster_zh


def _hydrate_readings(
    raw_rows: list[Any], parsed: list[ParsedReading]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    total = max(len(raw_rows), len(parsed))
    for index in range(total):
        base = raw_rows[index] if index < len(raw_rows) else {}
        if not isinstance(base, dict):
            base = {}
        row = dict(base)
        if index < len(parsed):
            item = parsed[index]
            row["label"] = item.label
            row["type"] = item.kind
            row["required"] = item.required
            if item.pages is not None:
                row["pages"] = item.pages
            if item.url:
                row["url"] = item.url
            elif item.path:
                existing = str(row.get("path") or "")
                path = existing if Path(existing).name == item.path else item.path
                row["path"] = path
                row.setdefault("url", "")
            else:
                row["url"] = ""
            if not row.get("id"):
                row["id"] = f"md-{index + 1}"
        else:
            row.setdefault("label", str(row.get("id") or ""))
        rows.append(row)
    return rows


def _hydrate_checks(
    raw_rows: list[Any], parsed: list[ParsedCheck]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    total = max(len(raw_rows), len(parsed))
    for index in range(total):
        base = raw_rows[index] if index < len(raw_rows) else {}
        if not isinstance(base, dict):
            base = {}
        row = dict(base)
        if index < len(parsed):
            row["label"] = parsed[index].label
            row["done"] = parsed[index].done
        if not row.get("id"):
            row["id"] = f"check-{index + 1}"
        rows.append(row)
    return rows


def hydrate_course_document(
    document: dict[str, Any], md_dir: Path
) -> dict[str, Any]:
    """Fill a slim course map's content fields from its Markdown export.

    A legacy document (content still in JSON) is returned unchanged: existing
    deployments must keep rendering exactly the document they have on disk.
    """
    if not is_split_document(document):
        return document
    out = copy.deepcopy(document)
    md_dir = Path(md_dir)
    parsed = parse_markdown_dir(md_dir)

    index = parsed.index
    for key, value in (
        ("name", index.name),
        ("title", index.title),
        ("semester", index.semester),
        ("course_url", index.course_url),
        ("updated_at", index.updated_at),
    ):
        if not out.get(key) and value:
            out[key] = value

    clusters = out.get("clusters") if isinstance(out.get("clusters"), dict) else {}

    # Top-level concepts are the source the Markdown was rendered from, so map
    # each lecture's ordered concept sections back onto them first.
    top_concepts = [row for row in out.get("concepts") or [] if isinstance(row, dict)]
    by_lecture: dict[int, list[dict[str, Any]]] = {}
    for concept in top_concepts:
        try:
            number = int(concept.get("lecture") or 0)
        except (TypeError, ValueError):
            number = 0
        by_lecture.setdefault(number, []).append(concept)

    content_by_id: dict[str, ParsedConcept] = {}
    for number, rows in by_lecture.items():
        lecture_md = parsed.lectures.get(number)
        if not lecture_md or not lecture_md.concepts:
            continue
        ordered = sorted(
            rows,
            key=lambda row: (int(row.get("page") or 0), str(row.get("id") or "")),
        )
        for concept, content in zip(ordered, lecture_md.concepts):
            concept_id = str(concept.get("id") or "")
            if concept_id:
                content_by_id[concept_id] = content
            concept["zh"] = content.zh or str(concept.get("zh") or "")
            concept["definition"] = content.definition
            concept["why"] = content.why
            en, cluster_zh = _concept_meta(concept, content, clusters)
            if en:
                concept["en"] = en
            if cluster_zh:
                concept["cluster_zh"] = cluster_zh
            concept["name"] = en or concept["zh"] or concept_id

    # Any concept whose lecture page was missing can still get its name from
    # concepts.md; definitions live only in the lecture page.
    if parsed.concepts_table.rows:
        by_cluster: dict[str, list[dict[str, Any]]] = {}
        for concept in top_concepts:
            by_cluster.setdefault(str(concept.get("cluster") or ""), []).append(concept)
        heading_to_cluster: dict[str, str] = {}
        for cluster_id, cluster in clusters.items():
            if not isinstance(cluster, dict):
                continue
            zh = str(cluster.get("zh") or cluster_id)
            en = str(cluster.get("en") or "")
            heading_to_cluster[zh] = str(cluster_id)
            if en:
                heading_to_cluster[f"{zh} · {en}"] = str(cluster_id)
        table_by_cluster: dict[str, list[ParsedConcept]] = {}
        for heading, concept in parsed.concepts_table.rows:
            cluster_id = heading_to_cluster.get(heading)
            if cluster_id is None:
                cluster_id = heading.split(" · ", 1)[0]
            table_by_cluster.setdefault(cluster_id, []).append(concept)
        for cluster_id, rows in by_cluster.items():
            table_rows = table_by_cluster.get(cluster_id) or []
            if not table_rows:
                continue
            ordered = sorted(
                rows,
                key=lambda row: (int(row.get("lecture") or 0), int(row.get("page") or 0)),
            )
            for concept, table in zip(ordered, table_rows):
                if not concept.get("zh") and table.zh:
                    concept["zh"] = table.zh
                if not concept.get("en") and table.en:
                    concept["en"] = table.en
                if not concept.get("name"):
                    concept["name"] = concept.get("en") or concept.get("zh") or ""

    top_by_id = {
        str(row.get("id")): row for row in top_concepts if row.get("id")
    }

    for lecture in [row for row in out.get("lectures") or [] if isinstance(row, dict)]:
        number = int(lecture.get("n") or 0)
        lecture_md = parsed.lectures.get(number)
        index_title = index.lecture_titles.get(number, ("", ""))
        if lecture_md:
            if lecture_md.zh and not lecture.get("zh"):
                lecture["zh"] = lecture_md.zh
            if lecture_md.title and not lecture.get("title"):
                lecture["title"] = lecture_md.title
            if lecture_md.module and not lecture.get("module"):
                lecture["module"] = lecture_md.module
            if lecture_md.date and not lecture.get("date"):
                lecture["date"] = lecture_md.date
            slides = lecture.get("slides")
            if isinstance(slides, dict) and lecture_md.slides_label and not slides.get("label"):
                slides["label"] = lecture_md.slides_label
            if isinstance(lecture.get("readings"), list) or lecture_md.readings:
                lecture["readings"] = _hydrate_readings(
                    lecture.get("readings") or [], lecture_md.readings
                )
            if isinstance(lecture.get("checks"), list) or lecture_md.checks:
                lecture["checks"] = _hydrate_checks(
                    lecture.get("checks") or [], lecture_md.checks
                )
        elif index_title[0]:
            if not lecture.get("zh"):
                lecture["zh"] = index_title[0]
            if index_title[1] and not lecture.get("date"):
                lecture["date"] = index_title[1]

        lecture_concepts = lecture.get("concepts")
        if isinstance(lecture_concepts, list):
            hydrated_rows: list[Any] = []
            for concept in lecture_concepts:
                if not isinstance(concept, dict):
                    hydrated_rows.append(concept)
                    continue
                concept_id = str(concept.get("id") or "")
                base = top_by_id.get(concept_id)
                if base is not None and set(concept) <= {"id"}:
                    merged = copy.deepcopy(base)
                    if not merged.get("page") and merged.get("pages"):
                        merged["page"] = merged["pages"][0]
                    hydrated_rows.append(merged)
                    continue
                content = content_by_id.get(concept_id)
                if content:
                    if not concept.get("zh"):
                        concept["zh"] = content.zh
                    en, cluster_zh = _concept_meta(concept, content, clusters)
                    if not concept.get("en") and en:
                        concept["en"] = en
                    if not concept.get("cluster_zh") and cluster_zh:
                        concept["cluster_zh"] = cluster_zh
                    if not concept.get("definition"):
                        concept["definition"] = content.definition
                    if not concept.get("why"):
                        concept["why"] = content.why
                if not concept.get("name"):
                    concept["name"] = concept.get("en") or concept.get("zh") or concept_id
                hydrated_rows.append(concept)
            lecture["concepts"] = hydrated_rows

    return out


def split_course_document(document: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return the wiring-only copy of *document* plus the moved field paths."""
    out = copy.deepcopy(document)
    moved: list[str] = []

    def drop(mapping: dict[str, Any], keys: tuple[str, ...], prefix: str) -> None:
        for key in keys:
            if key in mapping:
                mapping.pop(key)
                path = f"{prefix}.{key}" if prefix else key
                if path not in moved:
                    moved.append(path)

    drop(out, COURSE_CONTENT_KEYS, "")
    top_concepts = [
        row for row in out.get("concepts") or [] if isinstance(row, dict)
    ]
    for lecture in out.get("lectures") or []:
        if not isinstance(lecture, dict):
            continue
        drop(lecture, LECTURE_CONTENT_KEYS, "lectures[]")
        slides = lecture.get("slides")
        if isinstance(slides, dict):
            drop(slides, SLIDES_CONTENT_KEYS, "lectures[].slides")
        for reading in lecture.get("readings") or []:
            if isinstance(reading, dict):
                drop(reading, READING_CONTENT_KEYS, "lectures[].readings[]")
        lecture_concepts = lecture.get("concepts")
        if isinstance(lecture_concepts, list):
            slim_rows: list[Any] = []
            for concept in lecture_concepts:
                if not isinstance(concept, dict):
                    slim_rows.append(concept)
                    continue
                concept_id = concept.get("id")
                if concept_id and any(str(row.get("id") or "") == str(concept_id) for row in top_concepts):
                    slim_rows.append({"id": concept_id})
                    if "lectures[].concepts[] (ids only)" not in moved:
                        moved.append("lectures[].concepts[] (ids only)")
                else:
                    drop(concept, CONCEPT_CONTENT_KEYS, "lectures[].concepts[]")
                    slim_rows.append(concept)
            lecture["concepts"] = slim_rows
        for check in lecture.get("checks") or []:
            if isinstance(check, dict):
                drop(check, CHECK_CONTENT_KEYS, "lectures[].checks[]")
    for concept in out.get("concepts") or []:
        if isinstance(concept, dict):
            drop(concept, CONCEPT_CONTENT_KEYS, "concepts[]")

    _prune_defaults(out)
    out["schema_version"] = CONTENT_SCHEMA_VERSION
    return out, moved


def _drop_empty(mapping: dict[str, Any], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key in mapping and mapping[key] in ("", 0, False, None, [], {}):
            mapping.pop(key)


def _prune_defaults(document: dict[str, Any]) -> None:
    """Drop empty/default wiring values so the slim file stays small.

    The Pydantic models already default every pruned field; the values remain
    explicit whenever a course actually binds something.
    """
    for lecture in document.get("lectures") or []:
        if not isinstance(lecture, dict):
            continue
        _drop_empty(lecture, ("videos", "readings", "checks"))
        slides = lecture.get("slides")
        if isinstance(slides, dict):
            _drop_empty(
                slides,
                (
                    "pages",
                    "path",
                    "url",
                    "reading_workspace_id",
                    "reading_material_id",
                    "outline",
                    "note",
                ),
            )
        for reading in lecture.get("readings") or []:
            if isinstance(reading, dict):
                if reading.get("required") is True:
                    reading.pop("required", None)
                _drop_empty(
                    reading,
                    ("pages", "path", "reading_workspace_id", "reading_material_id", "note"),
                )
        for check in lecture.get("checks") or []:
            if isinstance(check, dict) and check.get("done") is False:
                check.pop("done", None)
        for concept in lecture.get("concepts") or []:
            if isinstance(concept, dict):
                _drop_empty(concept, ("pages", "page", "pre", "vs", "cluster", "lecture"))
    for concept in document.get("concepts") or []:
        if isinstance(concept, dict):
            _drop_empty(concept, ("pages", "page", "pre", "vs", "cluster", "lecture"))


__all__ = [
    "CONTENT_SCHEMA_VERSION",
    "ParsedConceptsTable",
    "ParsedConcept",
    "ParsedIndex",
    "ParsedLecture",
    "ParsedMarkdown",
    "hydrate_course_document",
    "is_split_document",
    "parse_concepts_markdown",
    "parse_index_markdown",
    "parse_lecture_markdown",
    "parse_markdown_dir",
    "split_course_document",
]
