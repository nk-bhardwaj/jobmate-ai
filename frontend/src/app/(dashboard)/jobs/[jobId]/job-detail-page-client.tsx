"use client";

import { JobDetailClient } from "../../../../components/jobs/job-detail";

export default function JobDetailPageClient({ jobId }: { jobId: string }) {
  return <JobDetailClient jobId={jobId} />;
}