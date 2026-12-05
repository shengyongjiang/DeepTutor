import { Suspense } from "react";
import { CourseMapPage } from "@/components/course-map/CourseMapPage";

export default function CourseMapRoute() {
  return (
    <Suspense fallback={null}>
      <CourseMapPage />
    </Suspense>
  );
}
