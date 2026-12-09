"use client";

import { useParams } from "next/navigation";
import { JobDetailClient } from "../../../../components/jobs/job-detail";

export default function JobDetailPageClient() {
  const { jobId } = useParams<{ jobId: string }>();
  return <JobDetailClient jobId={jobId} />;
}
