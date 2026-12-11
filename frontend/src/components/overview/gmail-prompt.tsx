"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Mail } from "lucide-react";
import { apiRequest } from "../../lib/api/client";

interface GmailConnectionStatus {
  connected: boolean;
  revoked_at: string | null;
}

export function GmailPrompt() {
  const [status, setStatus] = useState<GmailConnectionStatus | "error" | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiRequest<GmailConnectionStatus>("/api/v1/gmail/status", { method: "GET" })
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch(() => {
        // supplementary — the Settings page covers this on its own
        if (!cancelled) setStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (dismissed || status === null || status === "error" || status.connected) return null;

  const revoked = status.revoked_at !== null;

  return (
    <section
      aria-labelledby="gmail-prompt-heading"
      className="flex flex-col gap-4 rounded-2xl border border-teal-200 bg-teal-50/60 p-5 md:flex-row md:items-center md:justify-between"
    >
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-teal-700">
          <Mail size={18} aria-hidden="true" />
        </span>
        <div>
          <h2
            id="gmail-prompt-heading"
            className="text-sm font-semibold tracking-tight text-black"
          >
            {revoked
              ? "Gmail access expired — reconnect to keep finding jobs"
              : "Want more jobs? Connect Gmail (optional)"}
          </h2>
          <p className="mt-0.5 max-w-xl text-xs leading-relaxed text-slate-700">
            {revoked
              ? "Northline can't read your inbox until you reconnect. Job search still works without it."
              : "You can keep using Northline as-is. Connecting Gmail is optional — it reads job alerts and recruiter emails from your inbox to find roles early. It never sends, edits, or deletes email."}
          </p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-3 pl-13 md:pl-0">
        <Link
          href="/settings"
          className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-teal-200 bg-white px-4 text-sm font-semibold text-teal-800 transition-colors hover:bg-teal-50"
        >
          {revoked ? "Reconnect" : "Connect Gmail"}
          <ArrowRight size={14} aria-hidden="true" />
        </Link>
        <button
          type="button"
          onClick={() => setDismissed(true)}
          className="text-xs font-medium text-slate-600 hover:text-black"
        >
          {revoked ? "Later" : "No thanks, skip for now"}
        </button>
      </div>
    </section>
  );
}
