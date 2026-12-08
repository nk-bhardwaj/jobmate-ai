"use client";

import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../../../lib/api/client";
import { getAccessToken } from "../../../lib/auth/token";
import { downloadBlobUrl, fetchResumeBlobUrl } from "../../../lib/resumes/file";
import { ResumeSection, type ResumeSummary } from "../../../components/overview/resume-section";
import { ResumeViewer } from "../../../components/overview/resume-viewer";
import { UploadCard } from "../../../components/resumes/upload-card";

const POLL_MS = 3000;
const ACTIVE_STATUSES = new Set(["PENDING", "PROCESSING"]);

export default function ResumesClient() {
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [error, setError] = useState(false);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [viewError, setViewError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ name: string; url: string } | null>(null);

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
    const form = new FormData();
    form.append("file", file);
    if (description) form.append("description", description);

    const token = getAccessToken();
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/resumes`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        body: form,
      });
      if (!response.ok) {
        let message = "Upload failed. Please try again.";
        try {
          const data = await response.json();
          if (data && typeof data.detail === "string") message = data.detail;
        } catch {
          // non-JSON error body — keep the default message
        }
        return message;
      }
      const created = (await response.json()) as ResumeSummary;
      setResumes((prev) => (prev ? [created, ...prev] : [created]));
      return null;
    } catch {
      return "Upload failed. Check your connection and try again.";
    }
  }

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
        downloadBlobUrl(url, resume.file_name);
      }
    } catch {
      setViewError("Couldn't open this resume. Try again.");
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

  return (
    <div className="flex w-full flex-col gap-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
          My Resumes
        </h1>
        <p className="mt-1.5 text-sm text-slate-500">
          Upload resumes, watch parsing status, and preview the files behind your dossier.
        </p>
      </header>

      <UploadCard onUpload={uploadResume} />

      <ResumeSection
        resumes={resumes}
        error={error}
        openingId={openingId}
        viewError={viewError}
        onView={openResume}
        showEmptyState={false}
        showManageLink={false}
      />

      {resumes !== null && resumes.length === 0 && !error && (
        <p className="text-sm text-slate-500">No resumes yet — upload one above to get started.</p>
      )}

      {preview && <ResumeViewer name={preview.name} url={preview.url} onClose={closePreview} />}
    </div>
  );
}
