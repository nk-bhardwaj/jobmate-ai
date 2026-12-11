"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, CalendarPlus, Loader2, Trash2 } from "lucide-react";
import { ApiError, apiRequest } from "../../lib/api/client";
import { fromLocalInput, toLocalInput, type CalendarEvent } from "./types";

function formatWhen(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function defaultWhen(kind: CalendarEvent["kind"]): string {
  const start = new Date();
  start.setDate(start.getDate() + (kind === "INTERVIEW" ? 3 : 7));
  if (kind === "INTERVIEW") {
    start.setHours(10, 0, 0, 0);
  } else {
    start.setHours(9, 0, 0, 0);
  }
  return toLocalInput(start);
}

export function CalendarEventsSection({
  applicationId,
  jobTitle,
  onChanged,
}: {
  applicationId: string;
  jobTitle: string;
  onChanged: () => void;
}) {
  const [events, setEvents] = useState<CalendarEvent[] | null>(null);
  const [connected, setConnected] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // New-event form state
  const [adding, setAdding] = useState(false);
  const [kind, setKind] = useState<CalendarEvent["kind"]>("INTERVIEW");
  const [startsAt, setStartsAt] = useState(defaultWhen("INTERVIEW"));
  const [duration, setDuration] = useState(60);
  const [location, setLocation] = useState("");
  const [notes, setNotes] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      apiRequest<{ items: CalendarEvent[] }>(
        `/api/v1/calendar/events/application/${applicationId}`,
        { method: "GET" },
      ),
      apiRequest<{ connected: boolean }>("/api/v1/calendar/status", { method: "GET" }),
    ]).then(([eventsResult, statusResult]) => {
      if (cancelled) return;
      setEvents(eventsResult.status === "fulfilled" ? eventsResult.value.items : []);
      setConnected(statusResult.status === "fulfilled" ? statusResult.value.connected : false);
    });
    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  function chooseKind(next: CalendarEvent["kind"]) {
    setKind(next);
    setStartsAt(defaultWhen(next));
    setDuration(next === "INTERVIEW" ? 60 : 15);
  }

  function closeForm() {
    setAdding(false);
    setError(null);
    setLocation("");
    setNotes("");
  }

  async function create() {
    const iso = fromLocalInput(startsAt);
    if (!iso) {
      setError("Pick a valid date and time.");
      return;
    }
    setCreating(true);
    setError(null);
    try {
      const event = await apiRequest<CalendarEvent>(
        `/api/v1/calendar/events/application/${applicationId}`,
        {
          method: "POST",
          body: {
            kind,
            starts_at: iso,
            duration_minutes: duration,
            location: location.trim() || null,
            notes: notes.trim() || null,
          },
        },
      );
      setEvents((prev) =>
        [...(prev ?? []), event].sort((a, b) => a.starts_at.localeCompare(b.starts_at)),
      );
      closeForm();
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't add the event.");
    } finally {
      setCreating(false);
    }
  }

  async function remove(event: CalendarEvent) {
    if (!window.confirm(`Delete "${event.title}" from your calendar?`)) return;
    setBusyId(event.id);
    setError(null);
    try {
      await apiRequest(`/api/v1/calendar/events/${event.id}`, { method: "DELETE" });
      setEvents((prev) => (prev ? prev.filter((item) => item.id !== event.id) : prev));
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't delete the event.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section aria-labelledby="schedule-heading" className="card-elevated flex flex-col gap-3 p-5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 id="schedule-heading" className="text-base font-semibold tracking-tight text-black">
            Interviews &amp; reminders
          </h2>
          <p className="mt-0.5 text-xs text-slate-600">
            {connected ? "Synced to Google Calendar" : "Google Calendar not connected"}
          </p>
        </div>
        {connected && !adding && (
          <button
            type="button"
            onClick={() => setAdding(true)}
            className="inline-flex min-h-8 shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-black transition-colors hover:bg-slate-50"
          >
            <CalendarPlus size={12} aria-hidden="true" />
            Add
          </button>
        )}
      </div>

      {events === null ? (
        <div className="h-10 animate-pulse rounded-lg bg-slate-100" />
      ) : events.length > 0 ? (
        <ul className="divide-y divide-slate-100">
          {events.map((event) => (
            <li key={event.id} className="flex items-center gap-2.5 py-2.5 first:pt-0">
              <span
                className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  event.kind === "INTERVIEW"
                    ? "bg-amber-50 text-amber-800"
                    : "bg-sky-50 text-sky-800"
                }`}
              >
                {event.kind === "INTERVIEW" ? "Interview" : "Reminder"}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-black">{event.title}</p>
                <p className="truncate text-xs text-slate-600">
                  {formatWhen(event.starts_at)} · {event.duration_minutes} min
                  {event.location ? ` · ${event.location}` : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => remove(event)}
                disabled={busyId === event.id}
                aria-label={`Delete ${event.title}`}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-red-50 hover:text-red-600 disabled:opacity-60"
              >
                {busyId === event.id ? (
                  <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                ) : (
                  <Trash2 size={13} aria-hidden="true" />
                )}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-slate-600">Nothing scheduled for this application yet.</p>
      )}

      {connected === false && (
        <p className="flex flex-wrap items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs text-slate-700">
          <CalendarPlus size={13} aria-hidden="true" />
          Scheduling needs Google Calendar.
          <Link href="/settings" className="font-semibold text-teal-700 underline underline-offset-2">
            Connect it in Settings
          </Link>
        </p>
      )}

      {adding && connected && (
        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/50 p-3">
          <div className="flex flex-wrap gap-1.5">
            {(["INTERVIEW", "REMINDER"] as const).map((option) => (
              <button
                key={option}
                type="button"
                onClick={() => chooseKind(option)}
                aria-pressed={kind === option}
                className={`min-h-8 rounded-full border px-3 py-1 text-[11px] font-semibold transition-colors ${
                  kind === option
                    ? "border-teal-700 bg-teal-700 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {option === "INTERVIEW" ? "Interview" : "Follow-up reminder"}
              </button>
            ))}
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600">
              When
              <input
                type="datetime-local"
                value={startsAt}
                onChange={(e) => setStartsAt(e.target.value)}
                className="min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
              />
            </label>
            <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600">
              Duration (minutes)
              <input
                type="number"
                min={5}
                max={1440}
                step={5}
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value) || 0)}
                className="min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
              />
            </label>
            <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600 sm:col-span-2">
              Location (optional)
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Video link or address"
                className="min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
              />
            </label>
            <label className="flex flex-col gap-1 text-[11px] font-medium text-slate-600 sm:col-span-2">
              Notes (optional)
              <textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={2}
                placeholder={`Anything to remember about the ${jobTitle} ${kind === "INTERVIEW" ? "interview" : "follow-up"}`}
                className="w-full resize-y rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm text-black focus:border-teal-500 focus:ring-1 focus:ring-teal-500"
              />
            </label>
          </div>

          {error && (
            <p role="alert" className="flex items-center gap-1.5 text-xs text-red-700">
              <AlertCircle size={12} aria-hidden="true" />
              {error}
            </p>
          )}

          <div className="flex items-center justify-end gap-1.5">
            <button
              type="button"
              onClick={closeForm}
              disabled={creating}
              className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-60"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={create}
              disabled={creating || duration < 5 || duration > 1440}
              className="inline-flex min-h-8 items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {creating ? (
                <Loader2 size={12} className="animate-spin" aria-hidden="true" />
              ) : (
                <CalendarPlus size={12} aria-hidden="true" />
              )}
              {creating
                ? "Adding…"
                : kind === "INTERVIEW"
                  ? "Add interview"
                  : "Add reminder"}
            </button>
          </div>
        </div>
      )}

      {!adding && connected && error && (
        <p role="alert" className="flex items-center gap-1.5 text-xs text-red-700">
          <AlertCircle size={12} aria-hidden="true" />
          {error}
        </p>
      )}
    </section>
  );
}
