import { getAccessToken } from "../auth/token";
import type { ResumeSummary } from "../../components/resumes/resume-meta";

export const RESUME_ACCEPT = ".pdf,.docx";
const MAX_BYTES = 10 * 1024 * 1024;

/** Returns an error message if the file can't be uploaded, else null. */
export function validateResumeFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!name.endsWith(".pdf") && !name.endsWith(".docx")) {
    return "Only PDF or DOCX files are supported.";
  }
  if (file.size === 0) return "That file is empty.";
  if (file.size > MAX_BYTES) return "File is too large. Maximum size is 10 MB.";
  return null;
}

/** Upload a resume file; resolves to the created resume, throws Error with a user-facing message. */
export async function uploadResumeFile(
  file: File,
  description?: string,
): Promise<ResumeSummary> {
  const form = new FormData();
  form.append("file", file);
  if (description) form.append("description", description);

  const token = getAccessToken();
  let response: Response;
  try {
    response = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/resumes`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      body: form,
    });
  } catch {
    throw new Error("Upload failed. Check your connection and try again.");
  }

  if (!response.ok) {
    let message = "Upload failed. Please try again.";
    try {
      const data = await response.json();
      if (data && typeof data.detail === "string") message = data.detail;
    } catch {
      // non-JSON error body — keep the default message
    }
    throw new Error(message);
  }

  return (await response.json()) as ResumeSummary;
}

/** Fetch a resume's file with auth and expose it as a local blob URL. */
export async function fetchResumeBlobUrl(resume: {
  id: string;
  file_type: string;
}): Promise<{ url: string; isPdf: boolean }> {
  const token = getAccessToken();
  const response = await fetch(
    `${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/resumes/${resume.id}/download`,
    { headers: token ? { Authorization: `Bearer ${token}` } : undefined },
  );
  if (!response.ok) throw new Error("download failed");
  const blob = await response.blob();
  return {
    url: URL.createObjectURL(blob),
    isPdf: blob.type === "application/pdf" || resume.file_type === "application/pdf",
  };
}

/** Trigger a browser download for a blob URL, then release it. */
export function downloadBlobUrl(url: string, fileName: string) {
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
