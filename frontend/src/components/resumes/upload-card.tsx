"use client";

import { useRef, useState, type DragEvent, type FormEvent } from "react";
import { AlertCircle, FileText, Loader2, UploadCloud, X } from "lucide-react";

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPT = ".pdf,.docx";

function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!name.endsWith(".pdf") && !name.endsWith(".docx")) {
    return "Only PDF or DOCX files are supported.";
  }
  if (file.size === 0) return "That file is empty.";
  if (file.size > MAX_BYTES) return "File is too large. Maximum size is 10 MB.";
  return null;
}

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
  const [submitting, setSubmitting] = useState(false);

  function select(next: File | null) {
    setError(null);
    if (!next) {
      setFile(null);
      return;
    }
    const problem = validateFile(next);
    if (problem) {
      setFile(null);
      setError(problem);
      return;
    }
    setFile(next);
  }

  function clearFile() {
    select(null);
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
    const message = await onUpload(file, description.trim() || undefined);
    setSubmitting(false);
    if (message) {
      setError(message);
      return;
    }
    setDescription("");
    clearFile();
  }

  return (
    <section aria-labelledby="upload-heading" className="card-elevated p-6 md:p-7">
      <h2 id="upload-heading" className="text-base font-semibold tracking-tight text-slate-900">
        Upload a resume
      </h2>
      <p className="mt-1 text-sm text-slate-500">
        PDF or DOCX, up to 10 MB. Parsing and job discovery start automatically.
      </p>

      <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4">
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
          className={`rounded-2xl border border-dashed p-5 transition-colors duration-150 ${
            dragging ? "border-teal-400 bg-teal-50/60" : "border-slate-300 bg-slate-50/60"
          } ${file ? "" : "cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-300"}`}
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT}
            tabIndex={-1}
            className="sr-only"
            onChange={(e) => select(e.target.files?.[0] ?? null)}
          />

          {file ? (
            <div className="flex items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-500">
                  <FileText size={18} aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-900">{file.name}</p>
                  <p className="font-mono text-xs text-slate-500">{formatSize(file.size)}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={clearFile}
                aria-label="Remove file"
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2 text-center">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
                <UploadCloud size={20} aria-hidden="true" />
              </span>
              <p className="text-sm text-slate-700">
                Drag &amp; drop your resume, or{" "}
                <span className="font-semibold text-teal-700 underline-offset-2">browse</span>
              </p>
              <p className="text-xs text-slate-400">PDF or DOCX · max 10 MB</p>
            </div>
          )}
        </div>

        {file && (
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-semibold text-slate-600">
              Description <span className="font-normal text-slate-400">(optional)</span>
            </span>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              maxLength={1000}
              placeholder="e.g. Backend engineer, 5 years"
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-400 focus:outline-none focus:ring-2 focus:ring-teal-100"
            />
          </label>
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

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!file || submitting}
            className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all duration-150 hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? (
              <Loader2 size={15} className="animate-spin" aria-hidden="true" />
            ) : (
              <UploadCloud size={15} aria-hidden="true" />
            )}
            {submitting ? "Uploading…" : "Upload resume"}
          </button>
        </div>
      </form>
    </section>
  );
}
