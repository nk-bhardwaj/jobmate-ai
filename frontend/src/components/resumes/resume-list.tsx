"use client";

import { useState } from "react";
import { ChevronDown, Download, Eye, Loader2 } from "lucide-react";
import {
  FileTypeBadge,
  StatusBadge,
  formatDate,
  type ResumeSummary,
} from "./resume-meta";
import { ParsedResumeDetails } from "./parsed-resume-details";

export function ResumeList({
  resumes,
  openingId,
  downloadingId,
  onView,
  onDownload,
}: {
  resumes: ResumeSummary[];
  openingId: string | null;
  downloadingId: string | null;
  onView: (resume: ResumeSummary) => void;
  onDownload: (resume: ResumeSummary) => void;
}) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  return (
    <section aria-labelledby="resumes-heading" className="card-elevated overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-5 py-3.5 sm:px-6">
        <div className="flex items-center gap-2.5">
          <h2 id="resumes-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
            Resumes
          </h2>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">
            {resumes.length}
          </span>
        </div>
        <p className="hidden text-xs text-slate-400 sm:block">
          Select a resume to see what was parsed
        </p>
      </div>

      <ul className="divide-y divide-slate-100">
        {resumes.map((resume) => {
          const expanded = expandedId === resume.id;
          const isOpening = openingId === resume.id;
          const isDownloading = downloadingId === resume.id;

          return (
            <li key={resume.id} className={expanded ? "bg-slate-50/40" : undefined}>
              <div className="flex items-center gap-2 px-4 py-3.5 sm:px-6">
                <button
                  type="button"
                  onClick={() => setExpandedId(expanded ? null : resume.id)}
                  aria-expanded={expanded}
                  className="flex min-w-0 flex-1 items-center gap-3.5 text-left"
                >
                  <FileTypeBadge fileName={resume.file_name} fileType={resume.file_type} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {resume.file_name}
                    </p>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      <StatusBadge status={resume.parse_status} />
                      <span className="font-mono text-[11px]">{formatDate(resume.created_at)}</span>
                    </div>
                  </div>
                  <ChevronDown
                    size={16}
                    className={`shrink-0 text-slate-400 transition-transform duration-200 ${
                      expanded ? "rotate-180" : ""
                    }`}
                    aria-hidden="true"
                  />
                </button>

                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    onClick={() => onView(resume)}
                    disabled={isOpening}
                    aria-label={`View ${resume.file_name}`}
                    title="View"
                    className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition-colors duration-150 hover:bg-slate-50 hover:text-slate-950 disabled:opacity-60"
                  >
                    {isOpening ? (
                      <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                    ) : (
                      <Eye size={14} aria-hidden="true" />
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => onDownload(resume)}
                    disabled={isDownloading}
                    aria-label={`Download ${resume.file_name}`}
                    title="Download"
                    className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition-colors duration-150 hover:bg-slate-50 hover:text-slate-950 disabled:opacity-60"
                  >
                    {isDownloading ? (
                      <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                    ) : (
                      <Download size={14} aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              {expanded && (
                <div className="border-t border-slate-100 bg-slate-50/60 px-5 py-5 sm:px-6">
                  <ParsedResumeDetails resumeId={resume.id} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
