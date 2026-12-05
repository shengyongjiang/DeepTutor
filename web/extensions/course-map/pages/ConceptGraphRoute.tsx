"use client";

import { Suspense } from "react";

import { ConceptGraphPage } from "../components/ConceptGraphPage";

/** `/ext/course-map/concepts` — the same course as a graph of its concepts. */
export default function ConceptGraphRoute() {
  return (
    <Suspense fallback={null}>
      <ConceptGraphPage />
    </Suspense>
  );
}
