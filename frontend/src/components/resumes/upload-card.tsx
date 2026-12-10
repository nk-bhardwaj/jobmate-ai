"use client";

import { useRef, useState, type DragEvent, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, FileText, Loader2, UploadCloud, X } from "lucide-react";
import { RESUME_ACCEPT, validateResumeFile } from "../../lib/resumes/file";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function UploadCard({
  onUpload,
}: {
  /** Resolves to an error message, or null on success. */
  onUpload: (file: File, description?: string) => Promise<string | null>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [description, setDescription] = useState("");
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function select(next: File | null) {
    if (next) {
      setError(null);
      setSuccess(null);
    }
    if (!next) {
      setFile(null);
      return;
    }
    const problem = validateResumeFile(next);
    if (problem) {
      setFile(null);
      setError(problem);
      return;
    }
    setFile(next);
  }

  function clearFile() {
    setFile(null);
    setError(null);
    setSuccess(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    select(e.dataTransfer.files?.[0] ?? null);
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file || submitting) return;
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    const message = await onUpload(file, description.trim() || undefined);
    setSubmitting(false);
    if (message) {
      setError(message);
      return;
    }
    setSuccess("Resume uploaded — parsing started. You can track its status below.");
    setDescription("");
    setFile(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <section aria-label="Upload resume" className="card-elevated p-5">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={file ? undefined : () => inputRef.current?.click()}
            onKeyDown={
              file
                ? undefined
                : (e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      inputRef.current?.click();
                    }
                  }
            }
            role={file ? undefined : "button"}
            tabIndex={file ? undefined : 0}
            aria-label={file ? undefined : "Choose a resume file"}
            className={`flex min-w-0 flex-1 items-center gap-3 rounded-xl border border-dashed px-4 py-3 transition-colors duration-150 ${
              dragging ? "border-teal-400 bg-teal-50/60" : "border-slate-300 bg-slate-50/60"
            } ${file ? "" : "cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-300"}`}
          >
            <input
              ref={inputRef}
              type="file"
              accept={RESUME_ACCEPT}
              tabIndex={-1}
              className="sr-only"
              onChange={(e) => select(e.target.files?.[0] ?? null)}
            />

            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
              {file ? <FileText size={16} aria-hidden="true" /> : <UploadCloud size={16} aria-hidden="true" />}
            </span>

            <div className="min-w-0 flex-1">
              {file ? (
                <>
                  <p className="truncate text-sm font-medium text-black">{file.name}</p>
                  <p className="font-mono text-xs text-slate-800">{formatSize(file.size)}</p>
                </>
              ) : (
                <>
                  <p className="text-sm text-slate-800">
                    Drag &amp; drop or{" "}
                    <span className="font-semibold text-teal-700 underline-offset-2">browse</span>
                  </p>
                  <p className="text-xs text-slate-500">PDF or DOCX · max 10 MB</p>
                </>
              )}
            </div>

            {file && (
              <button
                type="button"
                onClick={clearFile}
                aria-label="Remove file"
                className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800"
              >
                <X size={15} aria-hidden="true" />
              </button>
            )}
          </div>

          <button
            type="submit"
            disabled={!file || submitting}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-teal-700 min-h-11 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? (
              <Loader2 size={15} className="animate-spin" aria-hidden="true" />
            ) : (
              <UploadCloud size={15} aria-hidden="true" />
            )}
            {submitting ? "Uploading…" : "Upload"}
          </button>
        </div>

        {file && (
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={1000}
            placeholder="Optional description — e.g. Backend engineer, 5 years"
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-black placeholder:text-slate-500 focus:border-teal-400 focus:outline-none focus:ring-2 focus:ring-teal-100"
          />
        )}

        {success && (
          <p
            role="status"
            className="flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-800"
          >
            <CheckCircle2 size={14} className="shrink-0" aria-hidden="true" />
            {success}
          </p>
        )}

        {error && (
          <p
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
          >
            <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
            {error}
          </p>
        )}
      </form>
    </section>
  );
}
