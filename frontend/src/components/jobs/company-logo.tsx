"use client";

import { useState } from "react";

// Listing URLs often point at these boards instead of the employer, so their
// favicon would be the board's logo on every row.
const JOB_BOARDS = [
  "himalayas.app",
  "jobicy.com",
  "greenhouse.io",
  "lever.co",
  "workable.com",
  "ashbyhq.com",
  "bamboohr.com",
  "smartrecruiters.com",
  "recruitee.com",
  "teamtailor.com",
  "linkedin.com",
  "indeed.com",
  "glassdoor.com",
];

function isJobBoard(host: string): boolean {
  return JOB_BOARDS.some((board) => host === board || host.endsWith(`.${board}`));
}

function guessDomain(applicationUrl: string, company: string | null): string | null {
  try {
    const host = new URL(applicationUrl).hostname.replace(/^www\./, "");
    if (host && !isJobBoard(host)) return host;
  } catch {
    // invalid URL — fall through to the company guess
  }

  if (!company) return null;
  const slug = company
    .toLowerCase()
    .replace(/\b(inc|ltd|llc|gmbh|plc|corp|co)\b\.?/g, "")
    .replace(/[^a-z0-9]+/g, "");
  return slug ? `${slug}.com` : null;
}

/** Company favicon, falling back to a monogram when no real logo is found. */
export function CompanyLogo({
  company,
  fallback,
  applicationUrl,
  size = "md",
}: {
  company: string | null;
  fallback: string;
  applicationUrl: string;
  size?: "sm" | "md" | "lg";
}) {
  const [failed, setFailed] = useState(false);
  const domain = guessDomain(applicationUrl, company);
  const initial = (company || fallback || "?").trim().charAt(0).toUpperCase();
  const sizeClass =
    size === "lg" ? "h-12 w-12" : size === "sm" ? "h-6 w-6" : "h-8 w-8";

  if (!domain || failed) {
    return (
      <span
        aria-hidden="true"
        className={`flex ${sizeClass} shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600`}
      >
        {initial}
      </span>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element -- tiny third-party favicon, not worth the image optimizer
    <img
      src={`https://www.google.com/s2/favicons?domain=${domain}&sz=64`}
      alt=""
      aria-hidden="true"
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={`${sizeClass} shrink-0 rounded-lg border border-slate-200 bg-white object-contain p-1`}
    />
  );
}
