import { Suspense } from "react";
import JobDetailPageClient from "./job-detail-page-client";

export const instant = false;

export default function JobDetailPage({ params }: { params: { jobId: string } }) {
  return (
    <Suspense fallback={null}>
      <JobDetailPageClient jobId={params.jobId} />
    </Suspense>
  );
}