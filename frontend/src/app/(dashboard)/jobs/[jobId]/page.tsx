"use client";

import { useParams } from "next/navigation";
import { JobDetailClient } from "../../../../components/jobs/job-detail";

export default function JobDetailPage() {
  const { jobId } = useParams<{ jobId: string }>();
  return <JobDetailClient jobId={jobId} />;
}