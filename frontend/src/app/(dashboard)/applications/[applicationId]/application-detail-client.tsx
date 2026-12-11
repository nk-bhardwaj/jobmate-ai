"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { apiRequest } from "../../../../lib/api/client";
import { ApplicationDetails } from "../../../../components/applications/application-details";
import type { Application } from "../../../../components/applications/types";

export default function ApplicationDetailClient() {
  const { applicationId } = useParams<{ applicationId: string }>();
  const router = useRouter();
  const [application, setApplication] = useState<Application | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiRequest<Application>(`/api/v1/applications/${applicationId}`, { method: "GET" })
      .then((data) => {
        if (!cancelled) setApplication(data);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  if (failed) {
    return (
      <div className="flex w-full flex-col gap-3">
        <p className="text-sm text-slate-700">This application was not found.</p>
        <Link href="/applications" className="text-xs font-semibold text-teal-700 underline">
          Back to all applications
        </Link>
      </div>
    );
  }

  if (!application) {
    return (
      <div className="card-elevated flex flex-col gap-3 p-6">
        <div className="h-6 w-56 animate-pulse rounded-lg bg-slate-100" />
        <div className="h-4 w-40 animate-pulse rounded-lg bg-slate-100" />
        <div className="mt-3 h-64 animate-pulse rounded-xl bg-slate-100" />
      </div>
    );
  }

  return (
    <ApplicationDetails
      application={application}
      onBack={() => router.push("/applications")}
      onSaved={setApplication}
      onRemoved={() => router.push("/applications")}
    />
  );
}
