"use client";

import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";

import type { ThemePackMeta } from "@/lib/theme-packs";

/**
 * One external theme pack, previewed from the colours its manifest publishes.
 *
 * Unlike the built-in tiles this is not a hand-maintained mockup: the pack
 * supplies `preview.background/foreground/primary/card`, so an unknown pack
 * still previews accurately on the very first page load.
 */
export function ThemePackCard({
  pack,
  selected,
  onSelect,
}: {
  pack: ThemePackMeta;
  selected: boolean;
  onSelect: (themeId: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const { background, card, foreground, primary } = pack.preview;
  const modeLabel =
    pack.mode === "light"
      ? t("Light")
      : pack.mode === "dark"
        ? t("Dark")
        : `${t("Light")} · ${t("Dark")}`;
  // One name, in the reader's own language — the built-in tiles do the same,
  // and two names on one 390px-wide card only ever fit as "Academic Pa… 学术纸…".
  const zh = (i18n?.language ?? "").startsWith("zh");
  const label = zh
    ? pack.name.zh || pack.name.en || pack.id
    : pack.name.en || pack.name.zh || pack.id;

  return (
    <button
      type="button"
      onClick={() => onSelect(pack.id)}
      aria-pressed={selected}
      className={`group relative flex min-w-0 flex-col items-stretch gap-2 rounded-xl border p-1.5 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] ${
        selected
          ? "border-[var(--foreground)] bg-[var(--card)] shadow-sm"
          : "border-[var(--border)]/60 bg-transparent hover:border-[var(--border)] hover:bg-[var(--muted)]/25"
      }`}
    >
      <div
        className="relative overflow-hidden rounded-lg ring-1 ring-black/10"
        style={{ aspectRatio: "5 / 3", background }}
      >
        {/* Content card + accent button, drawn from the manifest preview. */}
        <div
          className="absolute left-[18%] top-[16%] h-[62%] w-[64%] rounded-[5px] border"
          style={{ background: card ?? background, borderColor: foreground }}
        >
          <div
            className="absolute left-[10%] top-[16%] h-[3px] w-[52%] rounded-full"
            style={{ background: foreground, opacity: 0.85 }}
          />
          <div
            className="absolute left-[10%] top-[34%] h-[2px] w-[76%] rounded-full"
            style={{ background: foreground, opacity: 0.35 }}
          />
          <div
            className="absolute left-[10%] top-[46%] h-[2px] w-[64%] rounded-full"
            style={{ background: foreground, opacity: 0.35 }}
          />
          <div
            className="absolute bottom-[12%] left-[10%] h-[9px] w-[26%] rounded-[3px]"
            style={{ background: primary }}
          />
        </div>
        <span
          className="absolute right-1 top-1 rounded-full px-1.5 py-0.5 text-[9.5px] font-medium leading-none"
          style={{ background: primary, color: background }}
        >
          {modeLabel}
        </span>
        {selected && (
          <div className="absolute left-1.5 top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-[var(--foreground)] text-[var(--background)]">
            <Check className="h-2.5 w-2.5" strokeWidth={3} />
          </div>
        )}
      </div>
      <div className="flex min-w-0 items-center px-1 pb-0.5">
        <span
          title={label}
          className={`min-w-0 block truncate text-[12.5px] tracking-tight ${
            selected
              ? "font-medium text-[var(--foreground)]"
              : "text-[var(--muted-foreground)] group-hover:text-[var(--foreground)]"
          }`}
        >
          {label}
        </span>
      </div>
    </button>
  );
}
