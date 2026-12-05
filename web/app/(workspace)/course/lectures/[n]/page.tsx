"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslation } from "react-i18next";
import { ArrowLeft } from "lucide-react";
import { Suspense } from "react";
import { FeaturePage, PageHeader } from "@/components/layout/FeaturePage";
import { LectureHubPage } from "@/components/course-map/LectureHubPage";
import { courseMapCopy } from "@/components/course-map/copy";
import { scopedUrl } from "@/lib/workspace-scope";

export default function CourseLectureRoute() {
  const params = useParams<{ n: string }>();
  const { i18n } = useTranslation();
  const copy = courseMapCopy(i18n.language);
  const lecture = Math.floor(Number(params?.n));

  if (!Number.isSafeInteger(lecture) || lecture <= 0) {
    return (
      <FeaturePage>
        <Link
          href={scopedUrl("/course")}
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
