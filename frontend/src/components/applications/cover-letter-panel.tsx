"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ClipboardCopy, Download, Loader2, RefreshCw, Sparkles } from "lucide-react";
import { ApiError, apiRequest } from "../../lib/api/client";

interface CoverLetter {
  application_id: string;
  content: string;
  generated_at: string | null;
  edited_at: string | null;
  updated_at: string;
}

function formatStamp(value: string | null): string {
  if (!value) return "";
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function CoverLetterPanel({
  application,
  onError,
}: {
  application: { id: string; job: { title: string; company: string | null } };
  onError: (message: string) => void;
}) {
  const [saved, setSaved] = useState<CoverLetter | null | undefined>(undefined);
  const [text, setText] = useState("");
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [copied, setCopied] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest<CoverLetter | null>(
        `/api/v1/applications/${application.id}/cover-letter`,
        { method: "GET" },
      );
      setSaved(data);
      if (data) setText(data.content);
      setLoadFailed(false);
    } catch {
      setLoadFailed(true);
    }
  }, [application.id]);

  useEffect(() => {
    queueMicrotask(() => load());
  }, [load]);

  const dirty = text !== (saved?.content ?? "");

  // Warn before leaving the page with unsaved edits.
  useEffect(() => {
    if (!dirty) return;
    function warn(e: BeforeUnloadEvent) {
      e.preventDefault();
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  async function generate() {
    if (dirty && !window.confirm("Regenerating replaces your unsaved edits. Continue?")) return;
    setGenerating(true);
    try {
      const data = await apiRequest<CoverLetter>(
        `/api/v1/applications/${application.id}/cover-letter/generate`,
        { method: "POST" },
      );
      setSaved(data);
      setText(data.content);
    } catch (error) {
      onError(
        error instanceof ApiError ? error.message : "Couldn't generate a cover letter.",
      );
    } finally {
      setGenerating(false);
    }
  }

  async function save() {
    setSaving(true);
    try {
      const data = await apiRequest<CoverLetter>(
        `/api/v1/applications/${application.id}/cover-letter`,
        { method: "PUT", body: { content: text.trim() } },
      );
      setSaved(data);
      setText(data.content);
    } catch (error) {
      onError(error instanceof ApiError ? error.message : "Couldn't save the cover letter.");
    } finally {
      setSaving(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      onError("Couldn't copy to the clipboard.");
    }
  }

  function download() {
    const company = application.job.company ?? "application";
    const slug = `${application.job.title}-${company}`
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `cover-letter-${slug || "application"}.txt`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  }

  return (
    <section aria-labelledby={`cover-letter-${application.id}`} className="mt-4 border-t border-slate-100 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3
          id={`cover-letter-${application.id}`}
          className="text-xs font-semibold tracking-wide text-slate-700 uppercase"
        >
          Cover letter
        </h3>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={generate}
            disabled={generating || saving}
            className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium text-teal-700 transition-colors hover:bg-teal-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {generating ? (
              <Loader2 size={12} className="animate-spin" aria-hidden="true" />
            ) : saved ? (
              <RefreshCw size={12} aria-hidden="true" />
            ) : (
              <Sparkles size={12} aria-hidden="true" />
            )}
            {generating ? "Generating…" : saved ? "Regenerate" : "Generate"}
          </button>
          {saved && !generating && (
            <>
              <button
                type="button"
                onClick={copy}
                className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                <ClipboardCopy size={12} aria-hidden="true" />
                {copied ? "Copied" : "Copy"}
              </button>
              <button
                type="button"
                onClick={download}
                className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                <Download size={12} aria-hidden="true" />
                Download
              </button>
            </>
          )}
        </div>
      </div>

      {loadFailed ? (
        <p className="mt-2 flex items-center gap-2 text-xs text-red-700">
          <AlertCircle size={12} aria-hidden="true" />
          Couldn&apos;t reach the server for this cover letter.
          <button type="button" onClick={load} className="font-semibold underline">
            Retry
          </button>
        </p>
      ) : saved === undefined ? (
        <div className="mt-2 h-24 animate-pulse rounded-xl bg-slate-100" />
      ) : saved === null ? (
        <p className="mt-2 text-xs text-slate-600">
          No cover letter yet. Generate a draft from your resume and this job, then edit it.
        </p>
      ) : (
        <>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={12}
            maxLength={6000}
            disabled={generating}
            aria-label="Cover letter content"
            className="mt-2 w-full resize-y rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm leading-relaxed text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500 disabled:opacity-60"
          />
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] text-slate-500">
              {saved.edited_at
                ? `Edited ${formatStamp(saved.edited_at)}`
                : `Generated ${formatStamp(saved.generated_at)}`}
              {dirty && <span className="ml-1.5 font-semibold text-amber-700">· unsaved changes</span>}
            </p>
            <div className="flex items-center gap-2">
              {dirty && (
                <button
                  type="button"
                  onClick={() => setText(saved.content)}
                  className="text-xs font-medium text-slate-600 hover:text-black"
                >
                  Discard
                </button>
              )}
              <button
                type="button"
                onClick={save}
                disabled={!dirty || saving || generating || !text.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving ? <Loader2 size={12} className="animate-spin" aria-hidden="true" /> : null}
                {saving ? "Saving…" : "Save"}
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
