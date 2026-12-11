"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Upload } from "lucide-react";
import { apiRequest } from "../../../lib/api/client";
import { downloadBlobUrl, fetchResumeBlobUrl, uploadResumeFile } from "../../../lib/resumes/file";
import type { ResumeSummary } from "../../../components/resumes/resume-meta";
import { ResumeList } from "../../../components/resumes/resume-list";
import { ResumeViewer } from "../../../components/overview/resume-viewer";
import { UploadCard } from "../../../components/resumes/upload-card";
import { ProcessingTracker } from "../../../components/resumes/processing-tracker";

const POLL_MS = 3000;
const ACTIVE_STATUSES = new Set(["PENDING", "PROCESSING"]);

export default function ResumesClient() {
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [error, setError] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ name: string; url: string } | null>(null);
  const [trackingResumeId, setTrackingResumeId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest<{ resumes: ResumeSummary[] }>("/api/v1/resumes", {
        method: "GET",
      });
      setResumes(data.resumes);
      setError(false);
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async: state updates after the request resolves
    load();
  }, [load]);

  // While anything is parsing, keep the list fresh so statuses resolve on their own.
  const hasActive = resumes?.some((r) => ACTIVE_STATUSES.has(r.parse_status)) ?? false;
  useEffect(() => {
    if (!hasActive) return;
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [hasActive, load]);

  async function uploadResume(file: File, description?: string): Promise<string | null> {
    try {
      const created = await uploadResumeFile(file, description);
      setResumes((prev) => (prev ? [created, ...prev] : [created]));
      setUploadOpen(false);
      setTrackingResumeId(created.id);
      return null;
    } catch (error) {
      return error instanceof Error ? error.message : "Upload failed. Please try again.";
    }
  }

  async function openResume(resume: ResumeSummary) {
    setOpeningId(resume.id);
    setActionError(null);
    try {
      const { url, isPdf } = await fetchResumeBlobUrl(resume);
      if (isPdf) {
        setPreview((prev) => {
          if (prev) URL.revokeObjectURL(prev.url);
          return { name: resume.file_name, url };
        });
      } else {
        downloadBlobUrl(url, resume.file_name);
      }
    } catch {
      setActionError("Couldn't open this resume. Try again.");
    } finally {
      setOpeningId(null);
    }
  }

  async function downloadResume(resume: ResumeSummary) {
    setDownloadingId(resume.id);
    setActionError(null);
    try {
      const { url } = await fetchResumeBlobUrl(resume);
      downloadBlobUrl(url, resume.file_name);
    } catch {
      setActionError("Couldn't download this resume. Try again.");
    } finally {
      setDownloadingId(null);
    }
  }

  function closePreview() {
    setPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev.url);
      return null;
    });
  }

  const hasResumes = resumes !== null && resumes.length > 0;
  const showUpload = uploadOpen || (resumes !== null && resumes.length === 0);
  const trackingResume = resumes?.find((resume) => resume.id === trackingResumeId) ?? null;

  return (
    <div className="flex w-full flex-col gap-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl leading-tight font-semibold tracking-tight text-black sm:text-3xl">
            My Resumes
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Upload resumes and expand any row to see what Northline extracted.
          </p>
        </div>
        {hasResumes && (
          <button
            type="button"
            onClick={() => setUploadOpen((open) => !open)}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-teal-700 min-h-11 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800"
          >
            <Upload size={15} aria-hidden="true" />
            {uploadOpen ? "Close upload" : "Upload resume"}
          </button>
        )}
      </header>

      {showUpload && <UploadCard onUpload={uploadResume} />}

      {trackingResume && <ProcessingTracker resume={trackingResume} onReady={load} />}

      {error && (
        <div className="flex items-start justify-between gap-4 rounded-2xl border border-red-200 bg-red-50 p-5">
          <div className="flex items-start gap-3 text-red-900">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold">Unable to load resumes</p>
              <p className="mt-0.5 text-xs text-red-700">
                Couldn&apos;t retrieve your files. Try again.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={load}
            className="min-h-11 shrink-0 rounded-xl border border-red-300 bg-white px-4 py-2.5 text-xs font-semibold text-red-700 transition-colors hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      {resumes === null && !error && (
        <div className="card-elevated p-6">
          <div className="h-5 w-28 animate-pulse rounded-lg bg-slate-100" />
          <div className="mt-5 flex flex-col gap-3">
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      )}

      {hasResumes && (
        <ResumeList
          resumes={resumes}
          openingId={openingId}
          downloadingId={downloadingId}
          onView={openResume}
          onDownload={downloadResume}
        />
      )}

      {actionError && (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          {actionError}
        </p>
      )}

      {preview && <ResumeViewer name={preview.name} url={preview.url} onClose={closePreview} />}
    </div>
  );
}
