import Link from "next/link";
import { Sparkles, Upload } from "lucide-react";

export function OverviewHeader({ name, showUpload }: { name?: string; showUpload: boolean }) {
  return (
    <header className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
      <div>
        <div className="inline-flex items-center gap-1.5 rounded-full border border-teal-200/80 bg-teal-50/80 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800">
          <Sparkles size={11} className="text-teal-600" aria-hidden="true" />
          Career Intelligence
        </div>
        <h1 className="mt-2.5 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
          Welcome back{name ? `, ${name}` : ""}
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-slate-500">
          Northline continuously parses your resume dossier and evaluates verified opportunities
          matched to your actual experience.
        </p>
      </div>

      {showUpload && (
        <div className="flex shrink-0 items-center gap-3">
          <Link
            href="/resumes"
            className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all duration-150 hover:bg-teal-800 active:scale-[0.99]"
          >
            <Upload size={15} aria-hidden="true" />
            Upload resume
          </Link>
        </div>
      )}
    </header>
  );
}
