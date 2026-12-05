"use client";

import Link from "next/link";
import { useTranslation } from "react-i18next";
import { ArrowLeft } from "lucide-react";
import { Suspense } from "react";

import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import type { ExtensionPageProps } from "@/extensions/types";
import { scopedUrl } from "@/lib/workspace-scope";

import { LectureHubPage } from "../components/LectureHubPage";
import { courseMapCopy } from "../components/copy";

/** `/ext/course-map/lectures/[n]` — one lecture's hub, `n` from the URL. */
export default function LectureRoute({ params }: ExtensionPageProps) {
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const lecture = Math.floor(Number(params.n));

  if (!Number.isSafeInteger(lecture) || lecture <= 0) {
    return (
      <FeaturePage>
        <Link
          href={scopedUrl("/ext/course-map")}
          className="mb-5 inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <ArrowLeft size={14} /> {copy.backToCourseMap}
        </Link>
        <PageHeader title={copy.loadFailed} />
      </FeaturePage>
    );
  }

  return (
    <Suspense fallback={null}>
      <LectureHubPage lecture={lecture} />
    </Suspense>
  );
}
