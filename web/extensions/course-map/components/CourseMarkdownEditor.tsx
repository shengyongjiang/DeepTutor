"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Code, Eye, Lock, LockOpen, Save, X } from "lucide-react";

import {
  CourseMapRequestError,
  saveCourseDoc,
  setCourseDocLock,
  type CourseDocData,
} from "@/extensions/course-map/api";
import { CourseMarkdown } from "./CourseMarkdown";
import { courseMapCopy } from "./copy";

type ViewMode = "preview" | "source";

/**
 * One `courses/md/*.md` file as a card: preview or source editing, plus the
 * lock switch that keeps `scripts/course_md_export.py` from overwriting it.
 *
 * The saved content is the baseline; `draft` is what the textarea holds. A
 * save failure keeps the draft exactly as typed so a 409 or a dropped network
 * never costs the learner their edit.
 */
export function CourseMarkdownEditor({
  doc,
  onDocChange,
}: {
  doc: CourseDocData;
  onDocChange: (next: CourseDocData) => void;
}) {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const [mode, setMode] = useState<ViewMode>("preview");
  const [baseline, setBaseline] = useState(doc.content);
  const [draft, setDraft] = useState(doc.content);
  const [saving, setSaving] = useState(false);
  const [lockBusy, setLockBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const dirty = draft !== baseline;
  const canEdit = !doc.locked;

  useEffect(() => {
    setBaseline(doc.content);
    setDraft(doc.content);
  }, [doc.path, doc.content]);

  useEffect(() => {
    setMode("preview");
    setNotice("");
    setError("");
  }, [doc.path]);

  useEffect(() => {
    if (doc.locked && mode !== "preview") {
      setMode("preview");
      setDraft(baseline);
    }
  }, [doc.locked, mode, baseline]);

  const save = useCallback(async () => {
    if (!canEdit || saving) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await saveCourseDoc(doc.path, draft, doc.mtime);
      setBaseline(draft);
      onDocChange({
        ...doc,
        content: draft,
        mtime: result.mtime,
        size: result.size,
        locked: result.locked,
      });
      setNotice(copy.saved);
    } catch (caught: unknown) {
      if (caught instanceof CourseMapRequestError && caught.status === 409) {
        setError(/lock|锁定/i.test(caught.message) ? copy.fileLocked : copy.saveConflict);
      } else if (caught instanceof CourseMapRequestError && caught.status !== 0) {
        setError(caught.message || copy.saveFailed);
      } else if (caught instanceof Error && caught.message) {
        setError(caught.message);
      } else {
        setError(copy.saveFailed);
      }
    } finally {
      setSaving(false);
    }
  }, [canEdit, saving, doc, draft, onDocChange, copy.saved, copy.fileLocked, copy.saveConflict, copy.saveFailed]);

  useEffect(() => {
    if (mode !== "source" || !canEdit) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (dirty && !saving) void save();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mode, canEdit, dirty, saving, save]);

  useEffect(() => {
    if (!dirty) return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    const onClick = (event: MouseEvent) => {
      if (event.defaultPrevented) return;
      const target = event.target;
      const anchor = target instanceof Element ? target.closest("a[href]") : null;
      if (!anchor) return;
      if (window.confirm(copy.leaveConfirm)) return;
      event.preventDefault();
      event.stopPropagation();
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    document.addEventListener("click", onClick, true);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      document.removeEventListener("click", onClick, true);
    };
  }, [dirty, copy.leaveConfirm]);

  const switchMode = (next: ViewMode) => {
    if (next === mode) return;
    if (next === "source" && !canEdit) return;
    if (dirty && !window.confirm(copy.discardConfirm)) return;
    if (dirty) setDraft(baseline);
    setError("");
    setNotice("");
    setMode(next);
  };

  const cancel = () => {
    setDraft(baseline);
    setError("");
    setNotice("");
    setMode("preview");
  };

  const toggleLock = async () => {
    if (lockBusy) return;
    if (doc.locked) {
      if (!window.confirm(copy.unlockConfirm)) return;
    } else if (dirty) {
      if (!window.confirm(copy.discardConfirm)) return;
      setDraft(baseline);
      setMode("preview");
    }
    setLockBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await setCourseDocLock(doc.path, !doc.locked);
      if (!doc.locked) {
        setDraft(doc.content);
        setMode("preview");
      }
      onDocChange({ ...doc, content: doc.content, locked: result.locked });
    } catch (caught: unknown) {
      setError(caught instanceof Error && caught.message ? caught.message : copy.saveFailed);
    } finally {
      setLockBusy(false);
    }
  };

  const segmentClass = (active: boolean) =>
    active
      ? "inline-flex items-center gap-1 whitespace-nowrap rounded-md bg-[var(--foreground)] px-2.5 py-1 text-[11px] font-medium text-[var(--background)]"
      : "inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2.5 py-1 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)] disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <section className="min-w-0 max-w-full rounded-xl border border-[var(--border)] bg-[var(--card)]">
      <div className="flex min-w-0 max-w-full flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] px-3 py-2 sm:px-4">
        <span className="min-w-0 max-w-full truncate font-mono text-[11px] text-[var(--muted-foreground)]">
          {doc.path}
        </span>
        <div
          role="toolbar"
          aria-label={copy.mdToolbar}
          className="flex min-w-0 max-w-full flex-wrap items-center justify-end gap-1.5"
        >
          <div className="inline-flex shrink-0 rounded-lg border border-[var(--border)] bg-[var(--background)] p-0.5">
            <button
              type="button"
              aria-pressed={mode === "preview"}
              onClick={() => switchMode("preview")}
              className={segmentClass(mode === "preview")}
            >
              <Eye size={12} /> {copy.mdPreview}
            </button>
            <button
              type="button"
              aria-pressed={mode === "source"}
              disabled={!canEdit}
              onClick={() => switchMode("source")}
              className={segmentClass(mode === "source")}
            >
              <Code size={12} /> {copy.mdSource}
            </button>
          </div>

          {doc.locked ? (
            <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-[var(--border)] bg-[var(--muted)] px-2 py-1 text-[11px] text-[var(--muted-foreground)]">
              <Lock size={12} /> {copy.locked}
            </span>
          ) : null}
          <button
            type="button"
            disabled={lockBusy}
            onClick={() => void toggleLock()}
            className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-[var(--border)] px-2.5 py-1 text-[11px] text-[var(--foreground)] hover:bg-[var(--muted)] disabled:opacity-50"
          >
            {doc.locked ? <LockOpen size={12} /> : <Lock size={12} />}
            {doc.locked ? copy.unlockFile : copy.lockFile}
          </button>

          {mode === "source" && canEdit ? (
            <>
              <button
                type="button"
                disabled={!dirty || saving}
                onClick={() => void save()}
                className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg bg-[var(--primary)] px-2.5 py-1 text-[11px] font-medium text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
              >
                <Save size={12} /> {saving ? copy.saving : copy.save}
              </button>
              <button
                type="button"
                onClick={cancel}
                className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-[var(--border)] px-2.5 py-1 text-[11px] text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              >
                <X size={12} /> {copy.cancel}
              </button>
            </>
          ) : null}
        </div>
      </div>

      {notice ? (
        <p
          role="status"
          className="border-b border-[var(--border)] bg-[var(--muted)]/40 px-3 py-1.5 text-[11px] text-[var(--foreground)] sm:px-4"
        >
          {notice}
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="border-b border-[var(--border)] px-3 py-1.5 text-[11px] text-[var(--destructive)] sm:px-4"
        >
          {error}
        </p>
      ) : null}

      <div className="min-w-0 max-w-full p-3 sm:p-4">
        {mode === "preview" ? (
          <CourseMarkdown content={draft} path={doc.path} />
        ) : (
          <textarea
            aria-label={copy.mdSourceLabel}
            value={draft}
            readOnly={!canEdit}
            spellCheck={false}
            onChange={(event) => {
              setDraft(event.target.value);
              setNotice("");
            }}
            className="min-h-[50vh] w-full min-w-0 max-w-full resize-y rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 font-mono text-[12.5px] leading-relaxed text-[var(--foreground)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
          />
        )}
      </div>
    </section>
  );
}
