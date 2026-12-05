"use client";

import { Suspense } from "react";

import { CourseMapPage } from "../components/CourseMapPage";

/** `/ext/course-map` — the lecture map of the course this Space imported. */
export default function CourseMapRoute() {
  return (
    <Suspense fallback={null}>
      <CourseMapPage />
    </Suspense>
  );
}
