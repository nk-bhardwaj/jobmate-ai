"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  Check,
  ClipboardCopy,
  Download,
  ExternalLink,
  Loader2,
  MapPin,
  Pencil,
  RefreshCw,
  Sparkles,
  Trash2,
} from "lucide-react";
import { ApiError, apiRequest } from "../../lib/api/client";
import { CalendarEventsSection } from "../calendar/calendar-events-section";
import { ApplicationStatusBadge } from "./status-badge";
import {
  APPLICATION_STATUSES,
  STATUS_STYLES,
  type Application,
} from "./types";

interface CoverLetter {
  application_id: string;
  content: string;
  generated_at: string | null;
  edited_at: string | null;
  updated_at: string;
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatStamp(value: string | null): string {
  if (!value) return "";
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function countWords(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-[11px] font-medium text-slate-500">{label}</p>
      <div className="mt-1 text-sm text-black">{children}</div>
    </div>
  );
}

export function ApplicationDetails({
  application,
  onBack,
  onSaved,
  onRemoved,
}: {
  application: Application;
  onBack: () => void;
  onSaved: (updated: Application) => void;
  onRemoved: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [status, setStatus] = useState(application.status);
  const [appliedAt, setAppliedAt] = useState(application.applied_at ?? "");
  const [url, setUrl] = useState(application.application_url);
  const [notes, setNotes] = useState(application.notes ?? "");
  const [savingDetails, setSavingDetails] = useState(false);
  const [detailsError, setDetailsError] = useState<string | null>(null);

  function startEditing() {
    setStatus(application.status);
    setAppliedAt(application.applied_at ?? "");
    setUrl(application.application_url);
    setNotes(application.notes ?? "");
    setDetailsError(null);
    setEditing(true);
  }

  async function saveDetails() {
    setSavingDetails(true);
    setDetailsError(null);
    try {
      const updated = await apiRequest<Application>(`/api/v1/applications/${application.id}`, {
        method: "PATCH",
        body: {
          status,
          applied_at: appliedAt || null,
          application_url: url.trim(),
          notes: notes.trim() || null,
        },
      });
      onSaved(updated);
      setEditing(false);
    } catch (error) {
      setDetailsError(error instanceof ApiError ? error.message : "Couldn't save changes.");
    } finally {
      setSavingDetails(false);
    }
  }

  async function remove() {
    if (!window.confirm("Remove this application from your tracker?")) return;
    setSavingDetails(true);
    setDetailsError(null);
    try {
      await apiRequest(`/api/v1/applications/${application.id}`, { method: "DELETE" });
      onRemoved();
    } catch (error) {
      setDetailsError(
        error instanceof ApiError ? error.message : "Couldn't remove this application.",
      );
      setSavingDetails(false);
    }
  }

  return (
    <div className="flex w-full flex-col gap-5">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex w-fit items-center gap-1.5 text-xs font-semibold text-slate-600 transition-colors hover:text-black"
      >
        <ArrowLeft size={13} aria-hidden="true" />
        All applications
      </button>

      <header className="card-elevated flex flex-wrap items-start justify-between gap-3 p-5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl leading-tight font-semibold tracking-tight text-black sm:text-2xl">
              {application.job.title}
            </h1>
            <ApplicationStatusBadge status={application.status} />
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
            {application.job.company && (
              <span className="inline-flex items-center gap-1">
                <Building2 size={12} aria-hidden="true" />
                {application.job.company}
              </span>
            )}
            {application.job.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin size={12} aria-hidden="true" />
                {application.job.location}
              </span>
            )}
            <span>Saved {formatDate(application.created_at)}</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href={`/jobs/${application.job.id}`}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-black transition-colors hover:bg-slate-50"
          >
            View job
            <ExternalLink size={12} aria-hidden="true" />
          </Link>
          {application.application_url && (
            <a
              href={application.application_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800"
            >
              Open application
              <ExternalLink size={12} aria-hidden="true" />
            </a>
          )}
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div className="flex flex-col gap-5">
          {/* Details */}
          <section aria-labelledby="details-heading" className="card-elevated p-5">
            <div className="flex items-center justify-between gap-2">
              <h2
                id="details-heading"
                className="text-base font-semibold tracking-tight text-black"
              >
                Details
              </h2>
              {!editing && (
                <button
                  type="button"
                  onClick={startEditing}
                  className="inline-flex min-h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-black transition-colors hover:bg-slate-50"
                >
                  <Pencil size={12} aria-hidden="true" />
                  Edit
                </button>
              )}
            </div>

            {editing ? (
              <div className="mt-4 flex flex-col gap-3.5">
                <div>
                  <p className="text-[11px] font-medium text-slate-500">Status</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {APPLICATION_STATUSES.map((option) => {
                      const active = status === option;
                      return (
                        <button
                          key={option}
                          type="button"
                          onClick={() => setStatus(option)}
                          aria-pressed={active}
                          className={`min-h-8 rounded-full border px-3 py-1 text-[11px] font-semibold transition-colors ${
                            active
                              ? "border-teal-700 bg-teal-700 text-white"
                              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                          }`}
                        >
                          {STATUS_STYLES[option].label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600">
                  Applied on
                  <input
                    type="date"
                    value={appliedAt}
                    onChange={(e) => setAppliedAt(e.target.value)}
                    className="min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                  />
                </label>

                <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600">
                  Application URL
                  <input
                    type="url"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    className="min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                  />
                </label>

                <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600">
                  Notes
                  <textarea
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    rows={5}
                    placeholder="Recruiter contact, interview prep, follow-up date…"
                    className="w-full resize-y rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm leading-relaxed text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                  />
                </label>

                {detailsError && (
                  <p role="alert" className="flex items-center gap-1.5 text-xs text-red-700">
                    <AlertCircle size={12} aria-hidden="true" />
                    {detailsError}
                  </p>
                )}

                <div className="flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
                  <button
                    type="button"
                    onClick={remove}
                    disabled={savingDetails}
                    className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 disabled:opacity-60"
                  >
                    <Trash2 size={12} aria-hidden="true" />
                    Remove
                  </button>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setEditing(false)}
                      disabled={savingDetails}
                      className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-60"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={saveDetails}
                      disabled={savingDetails}
                      className="inline-flex min-h-8 items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {savingDetails && (
                        <Loader2 size={12} className="animate-spin" aria-hidden="true" />
                      )}
                      {savingDetails ? "Saving…" : "Save"}
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="mt-4 flex flex-col gap-3.5">
                <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                  <Field label="Status">
                    <ApplicationStatusBadge status={application.status} />
                  </Field>
                  <Field label="Applied on">{formatDate(application.applied_at)}</Field>
                </div>

                <div className="border-t border-slate-100 pt-3">
                  <Field label="Application URL">
                    {application.application_url ? (
                      <a
                        href={application.application_url}
                        target="_blank"
                        rel="noreferrer"
                        className="block break-all text-sm text-teal-700 underline-offset-2 hover:underline"
                      >
                        {application.application_url}
                      </a>
                    ) : (
                      <span className="text-slate-500">Not set</span>
                    )}
                  </Field>
                </div>

                <div className="border-t border-slate-100 pt-3">
                  <p className="text-[11px] font-medium text-slate-500">Notes</p>
                  <p className="mt-1 text-sm leading-relaxed whitespace-pre-wrap text-black">
                    {application.notes || <span className="text-slate-500">No notes yet</span>}
                  </p>
                </div>

                {detailsError && (
                  <p role="alert" className="flex items-center gap-1.5 text-xs text-red-700">
                    <AlertCircle size={12} aria-hidden="true" />
                    {detailsError}
                  </p>
                )}
              </div>
            )}
          </section>

          <CalendarEventsSection
            applicationId={application.id}
            jobTitle={application.job.title}
            onChanged={() => undefined}
          />
        </div>

        <CoverLetterEditor application={application} />
      </div>
    </div>
  );
}

function CoverLetterEditor({ application }: { application: Application }) {
  const [saved, setSaved] = useState<CoverLetter | null | undefined>(undefined);
  const [text, setText] = useState("");
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const load = useRef<() => Promise<void>>(async () => {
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
  });

  useEffect(() => {
    queueMicrotask(() => load.current());
  }, []);

  const dirty = text !== (saved?.content ?? "");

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
    setError(null);
    try {
      const data = await apiRequest<CoverLetter>(
        `/api/v1/applications/${application.id}/cover-letter/generate`,
        { method: "POST" },
      );
      setSaved(data);
      setText(data.content);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't generate a cover letter.");
    } finally {
      setGenerating(false);
    }
  }

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const data = await apiRequest<CoverLetter>(
        `/api/v1/applications/${application.id}/cover-letter`,
        { method: "PUT", body: { content: text.trim() } },
      );
      setSaved(data);
      setText(data.content);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save the cover letter.");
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
      setError("Couldn't copy to the clipboard.");
    }
  }

  function download() {
    const slug = `${application.job.title}-${application.job.company ?? ""}`
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `cover-letter-${slug || "application"}.txt`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  }

  return (
    <section
      aria-labelledby="cover-letter-heading"
      className="card-elevated flex flex-col gap-3 p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="cover-letter-heading"
            className="text-base font-semibold tracking-tight text-black"
          >
            Cover letter
          </h2>
          <p className="mt-0.5 text-xs text-slate-600">
            Tailored to this job from your resume. Edit freely, then save.
          </p>
        </div>
        <button
          type="button"
          onClick={generate}
          disabled={generating || saving}
          className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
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
      </div>

      {loadFailed ? (
        <p className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          <AlertCircle size={12} aria-hidden="true" />
          Couldn&apos;t reach the server for this cover letter.
          <button
            type="button"
            onClick={() => void load.current()}
            className="font-semibold underline"
          >
            Retry
          </button>
        </p>
      ) : saved === undefined ? (
        <div className="h-40 animate-pulse rounded-lg bg-slate-100" />
      ) : saved === null ? (
        <div className="flex flex-col items-center justify-center gap-2.5 rounded-xl border border-dashed border-slate-300 bg-slate-50/60 px-6 py-9 text-center">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-50 text-teal-700">
            <Sparkles size={16} aria-hidden="true" />
          </span>
          <p className="max-w-xs text-sm text-slate-700">
            No cover letter yet. Generate a draft from your resume and this job, then make it yours.
          </p>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <p className="text-slate-500">
              {saved.edited_at
                ? `Edited ${formatStamp(saved.edited_at)}`
                : `Generated ${formatStamp(saved.generated_at)}`}
              {dirty && (
                <span className="ml-1.5 font-semibold text-amber-700">· unsaved changes</span>
              )}
            </p>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={copy}
                className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                {copied ? (
                  <Check size={12} aria-hidden="true" />
                ) : (
                  <ClipboardCopy size={12} aria-hidden="true" />
                )}
                {copied ? "Copied" : "Copy"}
              </button>
              <button
                type="button"
                onClick={download}
                className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                <Download size={12} aria-hidden="true" />
                Download
              </button>
            </div>
          </div>

          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={14}
            maxLength={6000}
            disabled={generating}
            aria-label="Cover letter content"
            className="w-full flex-1 resize-y rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm leading-relaxed text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500 disabled:opacity-60"
          />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-mono text-[11px] text-slate-500">
              {countWords(text)} words · {text.length}/6000
            </p>
            <div className="flex items-center gap-1.5">
              {dirty && (
                <button
                  type="button"
                  onClick={() => setText(saved.content)}
                  className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
                >
                  Discard
                </button>
              )}
              <button
                type="button"
                onClick={save}
                disabled={!dirty || saving || generating || !text.trim()}
                className="inline-flex min-h-8 items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving && <Loader2 size={12} className="animate-spin" aria-hidden="true" />}
                {saving ? "Saving…" : "Save"}
              </button>
            </div>
          </div>
        </>
      )}

      {error && (
        <p role="alert" className="flex items-center gap-1.5 text-xs text-red-700">
          <AlertCircle size={12} aria-hidden="true" />
          {error}
        </p>
      )}
    </section>
  );
}
