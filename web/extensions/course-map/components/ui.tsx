"use client";

import type { ReactNode } from "react";
import { BookOpen, FileText, GraduationCap, HelpCircle, PlayCircle } from "lucide-react";
import { cn } from "@/shared/ui/styles";
import type { LectureStatus } from "@/extensions/course-map/api";

/** One place decides what each state looks like, so the map and the hub agree. */
export const STATUS_TONE: Record<LectureStatus, string> = {
  new: "border-[var(--border)] bg-[var(--muted)] text-[var(--muted-foreground)]",
  doing: "border-[var(--primary)]/40 bg-[var(--primary)]/10 text-[var(--foreground)]",
  done: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  blocked: "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
};

export function StatusPill({
  status,
  label,
  className,
}: {
  status: LectureStatus;
  label: string;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-tight",
        STATUS_TONE[status],
        className,
      )}
    >
      {label}
    </span>
  );
}

export function Badge({ children, icon }: { children: ReactNode; icon?: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-[var(--muted)] px-1.5 py-0.5 text-[11px] leading-tight text-[var(--muted-foreground)]">
      {icon}
      {children}
    </span>
  );
}

export const BADGE_ICONS = {
  video: <PlayCircle size={11} strokeWidth={1.8} />,
  slides: <FileText size={11} strokeWidth={1.8} />,
  readings: <BookOpen size={11} strokeWidth={1.8} />,
  quiz: <HelpCircle size={11} strokeWidth={1.8} />,
  mastery: <GraduationCap size={11} strokeWidth={1.8} />,
};

export function ProgressBar({ percent, className }: { percent: number; className?: string }) {
  return (
    <div
      className={cn("h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]", className)}
      role="progressbar"
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className="h-full rounded-full bg-[var(--primary)] transition-[width] duration-300"
        style={{ width: `${Math.min(100, Math.max(0, percent))}%` }}
      />
    </div>
  );
}

export function Card({
  title,
  action,
  children,
  className,
}: {
  title?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn(
        "min-w-0 rounded-xl border border-[var(--border)] bg-[var(--card)] p-3.5 shadow-[var(--dt-shadow-xs,0_0_0_1px_rgba(0,0,0,.04))] sm:p-4",
        className,
      )}
    >
      {(title || action) && (
        <header className="mb-3 flex min-w-0 flex-wrap items-center justify-between gap-x-2 gap-y-1.5">
          {title ? (
            <h2 className="min-w-0 break-words text-[13.5px] font-semibold text-[var(--foreground)]">
              {title}
            </h2>
          ) : (
            <span />
          )}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
