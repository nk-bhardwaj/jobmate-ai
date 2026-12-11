"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowRight, Building2, Loader2, MapPin, Save, Trash2, Pencil, ExternalLink } from "lucide-react";
import { ApiError, apiRequest } from "../../../lib/api/client";
import {
  APPLICATION_STATUSES,
  STATUS_STYLES,
  type Application,
  type ApplicationList,
  type ApplicationStatus,
} from "../../../components/applications/types";
import { ApplicationStatusBadge } from "../../../components/applications/status-badge";
import { CompanyLogo } from "../../../components/jobs/company-logo";
import { CoverLetterPanel } from "../../../components/applications/cover-letter-panel";

type Filter = ApplicationStatus | "ALL";

const STAT_ORDER: { key: ApplicationStatus; label: string }[] = [
  { key: "SAVED", label: "Saved" },
  { key: "APPLIED", label: "Applied" },
  { key: "INTERVIEW", label: "Interview" },
  { key: "OFFER", label: "Offers" },
  { key: "REJECTED", label: "Rejected" },
];

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

interface DraftFields {
  status: ApplicationStatus;
  applied_at: string | null;
  application_url: string;
  notes: string | null;
}

export default function ApplicationsClient() {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [stats, setStats] = useState<Record<string, number>>({});
  const [loadError, setLoadError] = useState(false);
  const [filter, setFilter] = useState<Filter>("ALL");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, DraftFields>>({});
  const [editingId, setEditingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" });
      setApplications(data.items);
      setStats(data.stats);
      setLoadError(false);
    } catch {
      setLoadError(true);
    }
  }, []);

  useEffect(() => {
    queueMicrotask(() => load());
  }, [load]);

  function getDraft(appId: string): DraftFields {
    const app = applications?.find((a) => a.id === appId);
    if (!app) return { status: "SAVED", applied_at: null, application_url: "", notes: null };
    return drafts[appId] ?? {
      status: app.status,
      applied_at: app.applied_at,
      application_url: app.application_url,
      notes: app.notes,
    };
  }

  function setDraft(appId: string, fields: Partial<DraftFields>) {
    const current = getDraft(appId);
    setDrafts((prev) => ({ ...prev, [appId]: { ...current, ...fields } }));
  }

  async function save(app: Application) {
    const d = drafts[app.id];
    if (!d) return;
    const body: Record<string, unknown> = {
      status: d.status,
      applied_at: d.applied_at,
      application_url: d.application_url,
      notes: d.notes,
    };
    setSavingId(app.id);
    setActionError(null);
    try {
      await apiRequest(`/api/v1/applications/${app.id}`, { method: "PATCH", body });
      await load();
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[app.id];
        return next;
      });
      setEditingId(null);
    } catch (error) {
      setActionError(error instanceof ApiError ? error.message : "Couldn't save changes.");
    } finally {
      setSavingId(null);
    }
  }

  async function remove(app: Application) {
    if (!confirm("Remove this application from your tracker?")) return;
    setSavingId(app.id);
    setActionError(null);
    try {
      await apiRequest(`/api/v1/applications/${app.id}`, { method: "DELETE" });
      await load();
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[app.id];
        return next;
      });
    } catch (error) {
      setActionError(error instanceof ApiError ? error.message : "Couldn't remove the application.");
    } finally {
      setSavingId(null);
    }
  }

  const visible =
    applications === null
      ? null
      : filter === "ALL"
        ? applications
        : applications.filter((item) => item.status === filter);

  return (
    <div className="flex w-full flex-col gap-6">
      <header>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-black sm:text-3xl">
          Application Tracker
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Saved roles and where each application stands. Click Edit to update a role, then Save to commit.
        </p>
      </header>

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {STAT_ORDER.map(({ key, label }) => (
          <div key={key} className="card-elevated px-4 py-3">
            <dt className="text-xs font-medium text-slate-600">{label}</dt>
            <dd className="mt-1 font-mono text-2xl font-semibold text-black tabular-nums">
              {(stats[key] ?? 0).toLocaleString()}
            </dd>
          </div>
        ))}
      </dl>

      <div className="flex flex-wrap items-center gap-2">
        {(["ALL", ...APPLICATION_STATUSES] as Filter[]).map((value) => {
          const active = filter === value;
          return (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              aria-pressed={active}
              className={`min-h-9 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "border-teal-700 bg-teal-700 text-white"
                  : "border-slate-200 bg-white text-slate-800 hover:bg-slate-50"
              }`}
            >
              {value === "ALL" ? "All" : STATUS_STYLES[value].label}
            </button>
          );
        })}
      </div>

      {loadError && (
        <div className="flex items-start justify-between gap-4 rounded-2xl border border-red-200 bg-red-50 p-5">
          <div className="flex items-start gap-3 text-red-900">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold">Unable to load applications</p>
              <p className="mt-0.5 text-xs text-red-700">Try again in a moment.</p>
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

      {actionError && (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          {actionError}
        </p>
      )}

      {applications === null && !loadError && (
        <div className="card-elevated p-6">
          <div className="flex flex-col gap-3">
            <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      )}

      {visible !== null && visible.length === 0 && (
        <section className="flex flex-col gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-6">
          <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
            Nothing tracked here yet
          </h2>
          <p className="max-w-lg text-sm text-slate-700">
            {applications && applications.length > 0
              ? "No applications with this status."
              : "Save a recommended job from the Jobs page to start tracking your applications."}
          </p>
          <Link
            href="/jobs"
            className="mt-2 inline-flex w-fit items-center gap-1.5 text-sm font-semibold text-teal-700 hover:text-teal-900"
          >
            Browse recommended jobs
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </section>
      )}

      {visible !== null && visible.length > 0 && (
        <ul className="flex flex-wrap gap-4 md:gap-6">
          {visible.map((application) => (
            <ApplicationCard
              key={application.id}
              application={application}
              draft={getDraft(application.id)}
              onEdit={(appId: string, fields: Partial<DraftFields>) => {
                setDraft(appId, fields);
                setEditingId(appId);
              }}
              onSave={save}
              onRemove={remove}
              onCancelEdit={() => setEditingId(null)}
              editing={editingId === application.id}
              saving={savingId === application.id}
              onError={setActionError}
            />
          ))}
        </ul>
      )}
    </div>
  );
}

function ApplicationCard({
  application,
  draft,
  onEdit,
  onSave,
  onRemove,
  onCancelEdit,
  editing,
  saving,
  onError,
}: {
  application: Application;
  draft: DraftFields;
  onEdit: (appId: string, fields: Partial<DraftFields>) => void;
  onSave: (app: Application) => void;
  onRemove: (app: Application) => void;
  onCancelEdit: () => void;
  editing: boolean;
  saving: boolean;
  onError: (message: string) => void;
}) {
  return (
    <li className="card-elevated w-full min-w-0 overflow-hidden p-5 sm:p-6 xl:w-[calc(50%-0.75rem)]">
      {/* Header: logo + title + status badge on left, actions stacked on right */}
      <header className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 sm:gap-4 min-w-0">
        <div className="flex items-center gap-3 min-w-0">
          <CompanyLogo
            company={application.job.company}
            fallback={application.job.title}
            applicationUrl={application.application_url}
            size="lg"
          />
          <Link
            href={`/jobs/${application.job.id}`}
            className="truncate text-sm font-semibold text-black hover:underline min-w-0"
          >
            {application.job.title}
          </Link>
          <ApplicationStatusBadge status={draft.status} />
        </div>
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 shrink-0 w-full sm:w-auto">
          {editing ? null : (
            <>
              <button
                type="button"
                onClick={() => onEdit(application.id, {})}
                aria-label="Edit"
                className="inline-flex items-center justify-center rounded-lg px-3 py-2 text-teal-600 hover:bg-teal-50 transition-colors"
              >
                <Pencil size={14} aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onRemove(application)}
                aria-label="Remove"
                className="inline-flex items-center justify-center rounded-lg px-3 py-2 text-red-600 hover:bg-red-50 transition-colors"
              >
                <Trash2 size={14} aria-hidden="true" />
              </button>
            </>
          )}
          <a
            href={application.application_url}
            target="_blank"
            rel="noreferrer"
            aria-label="Open listing"
            className="inline-flex items-center justify-center rounded-lg px-3 py-2 text-slate-500 hover:text-slate-800 hover:bg-slate-50 transition-colors"
          >
            <ExternalLink size={14} aria-hidden="true" />
          </a>
        </div>
      </header>

      {/* Meta info row: company, location, applied date */}
      <div className="mt-3 flex items-center gap-4 text-xs text-slate-600">
        {application.job.company && (
          <span className="flex items-center gap-1.5">
            <Building2 size={12} className="shrink-0" aria-hidden="true" />
            {application.job.company}
          </span>
        )}
        {application.job.location && (
          <span className="flex items-center gap-1.5">
            <MapPin size={12} className="shrink-0" aria-hidden="true" />
            {application.job.location}
          </span>
        )}
        <span className="flex items-center gap-1.5">
          <span className="text-slate-400">Saved</span>
          {formatDate(application.created_at)}
        </span>
      </div>

      {/* Editable fields section */}
      <section className="mt-4">
        {editing ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {/* Status */}
            <div className="sm:col-span-2 lg:col-span-1">
              <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
                Status
                <select
                  value={draft.status}
                  onChange={(e) =>
                    onEdit(application.id, { status: e.target.value as ApplicationStatus })
                  }
                  disabled={saving}
                  className="min-h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm text-black disabled:opacity-60 focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                >
                  {APPLICATION_STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {STATUS_STYLES[status].label}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {/* Applied on */}
            <div className="sm:col-span-2 lg:col-span-1">
              <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
                Applied on
                <input
                  type="date"
                  value={draft.applied_at ?? ""}
                  onChange={(e) =>
                    onEdit(application.id, { applied_at: e.target.value || null })
                  }
                  disabled={saving}
                  className="min-h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm text-black disabled:opacity-60 focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                />
              </label>
            </div>

            {/* Application URL */}
            <div className="sm:col-span-2 lg:col-span-2">
              <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
                Application URL
                <input
                  type="url"
                  value={draft.application_url}
                  onChange={(e) => onEdit(application.id, { application_url: e.target.value })}
                  disabled={saving}
                  className="min-h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm text-black disabled:opacity-60 focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                />
              </label>
            </div>

            {/* Notes */}
            <div className="col-span-full">
              <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
                Notes
                <textarea
                  value={draft.notes ?? ""}
                  onChange={(e) => onEdit(application.id, { notes: e.target.value.trim() || null })}
                  disabled={saving}
                  rows={3}
                  placeholder="Recruiter contact, next steps, follow-up date…"
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-black resize-none w-full focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
                  style={{ minHeight: "4rem" }}
                />
              </label>
            </div>

            {/* Action buttons */}
            <div className="col-span-full flex items-end gap-2">
              <button
                type="button"
                onClick={() => onSave(application)}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-medium bg-teal-700 text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving ? (
                  <>
                    <Loader2 size={11} className="animate-spin" aria-hidden="true" />
                    Saving…
                  </>
                ) : (
                  <>
                    <Save size={12} aria-hidden="true" />
                    Save
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={onCancelEdit}
                className="inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {/* Read-only applied date */}
            {application.applied_at ? (
              <div className="flex items-center gap-2">
                <span className="text-slate-400 text-xs">Applied on</span>
                <span className="text-sm text-slate-700 font-medium">
                  {new Date(application.applied_at).toLocaleDateString()}
                </span>
              </div>
            ) : null}

            {/* Read-only notes */}
            <div className="border-t border-slate-100 pt-3">
              <p className="text-xs font-medium text-slate-600">Notes</p>
              <p className="mt-1 text-sm text-slate-700">
                {application.notes || "No notes"}
              </p>
            </div>
          </div>
        )}
      </section>

      <CoverLetterPanel application={application} onError={onError} />
    </li>
  );
}