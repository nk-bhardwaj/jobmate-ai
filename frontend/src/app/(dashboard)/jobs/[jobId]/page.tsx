import { Suspense } from "react";
import JobDetailPageClient from "./job-detail-page-client";

export const instant = false;

export default async function JobDetailPage({
  params,
}: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  return (
    <Suspense fallback={null}>
      <JobDetailPageClient jobId={jobId} />
    </Suspense>
  );
}