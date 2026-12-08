import { getAccessToken } from "../auth/token";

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
