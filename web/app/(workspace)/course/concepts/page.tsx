import { Suspense } from "react";
import { ConceptGraphPage } from "@/components/course-map/ConceptGraphPage";

export default function CourseConceptsRoute() {
  return (
    <Suspense fallback={null}>
      <ConceptGraphPage />
    </Suspense>
  );
}
