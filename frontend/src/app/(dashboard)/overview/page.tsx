"use client";

import { useEffect, useState } from "react";
import { apiRequest } from "../../../lib/api/client";
import { getAccessToken } from "../../../lib/auth/token";
import { useAuth } from "../../../lib/auth/context";
import { OverviewHeader } from "../../../components/overview/overview-header";
import { ResumeSection, type ResumeSummary } from "../../../components/overview/resume-section";
import {
  RecommendedSection,
  type RecommendedJob,
} from "../../../components/overview/recommended-section";
import { StatsSection, type UserStats } from "../../../components/overview/stats-section";
import { ResumeViewer } from "../../../components/overview/resume-viewer";
import { HowItWorks } from "../../../components/overview/how-it-works";
import { WorkspaceLinks } from "../../../components/overview/workspace-links";

export default function OverviewPage() {
  const { user, isLoading } = useAuth();
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [resumesError, setResumesError] = useState(false);
  const [jobs, setJobs] = useState<RecommendedJob[]>([]);
  const [stats, setStats] = useState<UserStats | null>(null);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [viewError, setViewError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ name: string; url: string } | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      apiRequest<{ resumes: ResumeSummary[] }>("/api/v1/resumes", { method: "GET" }),
      apiRequest<{ items: RecommendedJob[]; total: number }>("/api/v1/jobs/recommended?limit=5", {
        method: "GET",
      }),
      apiRequest<UserStats>("/api/v1/stats", { method: "GET" }),
    ]).then(([resumeResult, jobResult, statsResult]) => {
      if (cancelled) return;
      if (resumeResult.status === "fulfilled") {
        setResumes(resumeResult.value.resumes);
      } else {
        setResumesError(true);
        setResumes([]);
      }
      if (jobResult.status === "fulfilled") {
        setJobs(jobResult.value.items);
      }
      if (statsResult.status === "fulfilled") setStats(statsResult.value);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  async function openResume(resume: ResumeSummary) {
    setOpeningId(resume.id);
    setViewError(null);
    try {
      const token = getAccessToken();
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/resumes/${resume.id}/download`,
        { headers: token ? { Authorization: `Bearer ${token}` } : undefined },
      );
      if (!response.ok) throw new Error("download failed");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const isPdf = blob.type === "application/pdf" || resume.file_type === "application/pdf";
      if (isPdf) {
        setPreview((prev) => {
          if (prev) URL.revokeObjectURL(prev.url);
          return { name: resume.file_name, url };
        });
      } else {
        // Browsers can't render DOCX inline — download it instead.
        const link = document.createElement("a");
        link.href = url;
        link.download = resume.file_name;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
      }
    } catch {
      setViewError("Couldn't open this resume. Try again, or download it from My Resumes.");
    } finally {
      setOpeningId(null);
    }
  }

  function closePreview() {
    setPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev.url);
      return null;
    });
  }

  const hasResumes = resumes !== null && resumes.length > 0;
  const hasRecommendations = jobs.length > 0;

  return (
    <div className="flex w-full flex-col gap-8">
      <OverviewHeader name={isLoading ? undefined : user?.name} showUpload={hasResumes} />

      {stats && <StatsSection stats={stats} />}

      {hasRecommendations ? (
        <div className="grid items-start gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <RecommendedSection jobs={jobs} />
          </div>
          <div className="lg:col-span-5">
            <ResumeSection
              resumes={resumes}
              error={resumesError}
              openingId={openingId}
              viewError={viewError}
              onView={openResume}
            />
          </div>
        </div>
      ) : (
        <ResumeSection
          resumes={resumes}
          error={resumesError}
          openingId={openingId}
          viewError={viewError}
          onView={openResume}
        />
      )}

      {resumes !== null && !resumesError && !hasResumes && <HowItWorks />}

      <WorkspaceLinks />

      {preview && <ResumeViewer name={preview.name} url={preview.url} onClose={closePreview} />}
    </div>
  );
}
