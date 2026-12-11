"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle } from "lucide-react";
import { apiRequest } from "../../../lib/api/client";
import {
  RESUME_ACCEPT,
  downloadBlobUrl,
  fetchResumeBlobUrl,
  uploadResumeFile,
  validateResumeFile,
} from "../../../lib/resumes/file";
import { useAuth } from "../../../lib/auth/context";
import { OverviewHeader } from "../../../components/overview/overview-header";
import { ResumeSection, type ResumeSummary } from "../../../components/overview/resume-section";
import {
  RecommendedSection,
  type RecommendedJob,
} from "../../../components/overview/recommended-section";
import { StatsSection } from "../../../components/overview/stats-section";
import { ApplicationsSection } from "../../../components/overview/applications-section";
import type { UserStats } from "../../../components/overview/stats-types";
import { ProcessingTracker } from "../../../components/resumes/processing-tracker";
import { UpcomingSchedule } from "../../../components/calendar/upcoming-schedule";
import { GmailPrompt } from "../../../components/overview/gmail-prompt";
import { ResumeViewer } from "../../../components/overview/resume-viewer";
import { HowItWorks } from "../../../components/overview/how-it-works";
import type { ApplicationList } from "../../../components/applications/types";

function StatusBanner({
  message,
  onOpenTracker,
}: {
  message: string | null;
  onOpenTracker: () => void;
}) {
  if (!message) return null;
  return (
    <p
      role="status"
      className="flex flex-wrap items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3.5 py-2.5 text-xs text-teal-800"
    >
      <CheckCircle size={14} className="shrink-0" aria-hidden="true" />
      {message}
      <button
        type="button"
        onClick={onOpenTracker}
        className="font-semibold underline underline-offset-2 hover:text-teal-950"
      >
        Open tracker
      </button>
    </p>
  );
}

export default function OverviewPage() {
  const { user, isLoading } = useAuth();
  const router = useRouter();
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [resumesError, setResumesError] = useState(false);
  const [jobs, setJobs] = useState<RecommendedJob[]>([]);
  const [stats, setStats] = useState<UserStats | null>(null);
  const [appliedJobIds, setAppliedJobIds] = useState<Set<string>>(new Set());
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [viewError, setViewError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ name: string; url: string } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState(false);
  const [trackingResumeId, setTrackingResumeId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const uploadInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      apiRequest<{ resumes: ResumeSummary[] }>("/api/v1/resumes", { method: "GET" }),
      apiRequest<{ items: RecommendedJob[]; total: number }>("/api/v1/jobs/recommended?limit=5", {
        method: "GET",
      }),
      apiRequest<UserStats>("/api/v1/stats", { method: "GET" }),
      apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" }),
    ]).then(([resumeResult, jobResult, statsResult, applicationResult]) => {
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
      if (applicationResult.status === "fulfilled") {
        setAppliedJobIds(new Set(applicationResult.value.items.map((item) => item.job.id)));
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  async function openResume(resume: ResumeSummary) {
    setOpeningId(resume.id);
    setViewError(null);
    try {
      const { url, isPdf } = await fetchResumeBlobUrl(resume);
      if (isPdf) {
        setPreview((prev) => {
          if (prev) URL.revokeObjectURL(prev.url);
          return { name: resume.file_name, url };
        });
      } else {
        // Browsers can't render DOCX inline — download it instead.
        downloadBlobUrl(url, resume.file_name);
      }
    } catch {
      setViewError("Couldn't open this resume. Try again, or download it from My Resumes.");
    } finally {
      setOpeningId(null);
    }
  }

  async function handleUploadFile(file: File | undefined) {
    if (!file) return;
    const problem = validateResumeFile(file);
    if (problem) {
      setUploadError(problem);
      return;
    }
    setUploading(true);
    setUploadError(null);
    setUploadSuccess(false);
    try {
      const created = await uploadResumeFile(file);
      setResumes((prev) => (prev ? [created, ...prev] : [created]));
      setResumesError(false);
      setTrackingResumeId(created.id);
      setUploadSuccess(true);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Upload failed. Please try again.");
    } finally {
      setUploading(false);
      setTimeout(() => setUploadSuccess(false), 4000);
    }
  }

  function closePreview() {
    setPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev.url);
      return null;
    });
  }

  const hasResumes = resumes !== null && resumes.length > 0;
  const feedJobs = jobs;
  const hasRecommendations = feedJobs.length > 0;
  const hasTracked = feedJobs.some((job) => appliedJobIds.has(job.id));
  const trackingResume = resumes?.find((resume) => resume.id === trackingResumeId) ?? null;

  return (
    <div className="flex w-full flex-col gap-8 md:gap-12">
      <OverviewHeader
        name={isLoading ? undefined : user?.name}
        showUpload={hasResumes}
        uploading={uploading}
        onUploadClick={() => uploadInputRef.current?.click()}
      />
      <input
        ref={uploadInputRef}
        type="file"
        accept={RESUME_ACCEPT}
        className="sr-only"
        onChange={(e) => {
          void handleUploadFile(e.target.files?.[0]);
          e.target.value = "";
        }}
      />

      <StatusBanner message={statusMessage} onOpenTracker={() => router.push("/applications")} />

      {!trackingResume && <GmailPrompt />}

      {/* Right after upload this is the focus; when discovery finishes it shows the new matches. */}
      {trackingResume && <ProcessingTracker resume={trackingResume} />}

      {uploadError && (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          {uploadError}
        </p>
      )}
      {uploadSuccess && (
        <p
          role="status"
          className="flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3.5 py-2.5 text-xs text-teal-700"
        >
          <CheckCircle size={14} className="shrink-0" aria-hidden="true" />
          Resume uploaded — processing has started above.
        </p>
      )}

      {hasRecommendations ? (
        <>
          <RecommendedSection
            jobs={feedJobs}
            appliedJobIds={appliedJobIds}
            onSave={async (job) => {
              await apiRequest(`/api/v1/applications/jobs/${job.id}`, { method: "POST" });
            }}
            onSaved={(job) => {
              setAppliedJobIds((prev) => new Set(prev).add(job.id));
              setStatusMessage(`“${job.title}” saved to your tracker.`);
            }}
            onError={setStatusMessage}
          />
          <ResumeSection
            resumes={resumes}
            error={resumesError}
            openingId={openingId}
            viewError={viewError}
            onView={openResume}
            onUploadClick={() => uploadInputRef.current?.click()}
            uploading={uploading}
          />
        </>
      ) : (
        <ResumeSection
          resumes={resumes}
          error={resumesError}
          openingId={openingId}
          viewError={viewError}
          onView={openResume}
          onUploadClick={() => uploadInputRef.current?.click()}
          uploading={uploading}
        />
      )}
      {hasTracked && !hasRecommendations && (
        <p className="text-sm text-slate-700">
          All recommended jobs are in your tracker.
        </p>
      )}

      {stats && <StatsSection stats={stats} />}
      {stats && <ApplicationsSection stats={stats.applications} />}
      <UpcomingSchedule />

      {resumes !== null && !resumesError && !hasResumes && <HowItWorks />}

      {preview && <ResumeViewer name={preview.name} url={preview.url} onClose={closePreview} />}
    </div>
  );
}
