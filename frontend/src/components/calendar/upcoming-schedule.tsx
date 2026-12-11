"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CalendarDays, Clock, MapPin } from "lucide-react";
import { apiRequest } from "../../lib/api/client";
import type { CalendarEvent } from "./types";

function formatWhen(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function UpcomingSchedule({ refreshKey = 0 }: { refreshKey?: number }) {
  const [events, setEvents] = useState<CalendarEvent[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiRequest<{ items: CalendarEvent[] }>("/api/v1/calendar/events/upcoming", { method: "GET" })
      .then((data) => {
        if (!cancelled) setEvents(data.items);
      })
      .catch(() => {
        // supplementary — Settings shows connection errors
        if (!cancelled) setEvents([]);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  if (events === null) {
    return (
      <section className="card-elevated flex flex-col gap-3 p-5 md:p-6">
        <div className="h-5 w-40 animate-pulse rounded-lg bg-slate-100" />
        <div className="h-10 animate-pulse rounded-xl bg-slate-100" />
      </section>
    );
  }

  return (
    <section aria-labelledby="schedule-heading" className="card-elevated flex flex-col gap-3 p-5 md:p-6">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <CalendarDays size={16} className="text-teal-700" aria-hidden="true" />
          <h2 id="schedule-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
            Upcoming interviews &amp; reminders
          </h2>
        </div>
        <Link href="/settings" className="text-xs font-semibold text-teal-700 hover:text-teal-900">
          Calendar settings
        </Link>
      </div>

      {events.length === 0 ? (
        <p className="text-sm text-slate-700">
          Nothing scheduled in the next 30 days. Add interviews or follow-up reminders from an
          application.
        </p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {events.map((event) => (
            <li key={event.id} className="flex items-center gap-3 py-2.5 first:pt-0">
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                  event.kind === "INTERVIEW"
                    ? "bg-amber-50 text-amber-700"
                    : "bg-sky-50 text-sky-700"
                }`}
              >
                {event.kind === "INTERVIEW" ? (
                  <Clock size={14} aria-hidden="true" />
                ) : (
                  <CalendarDays size={14} aria-hidden="true" />
                )}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-black">{event.title}</p>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-3 text-xs text-slate-600">
                  <span>{formatWhen(event.starts_at)}</span>
                  {event.location && (
                    <span className="inline-flex items-center gap-1 truncate">
                      <MapPin size={11} aria-hidden="true" />
                      {event.location}
                    </span>
                  )}
                </div>
              </div>
              <Link
                href={`/applications/${event.application_id}`}
                className="shrink-0 text-xs font-semibold text-teal-700 hover:text-teal-900"
              >
                Open
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
