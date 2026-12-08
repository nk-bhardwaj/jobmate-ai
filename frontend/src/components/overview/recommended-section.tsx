import Link from "next/link";
import { ArrowRight, Building2, MapPin } from "lucide-react";

export interface RecommendedJob {
  id: string;
  title: string;
  company: string | null;
  location: string | null;
  match: { relevance_score: number };
}

const AVATAR_TONES = [
  "bg-teal-50 text-teal-700 border-teal-200/70",
  "bg-sky-50 text-sky-700 border-sky-200/70",
  "bg-indigo-50 text-indigo-700 border-indigo-200/70",
  "bg-amber-50 text-amber-700 border-amber-200/70",
  "bg-emerald-50 text-emerald-700 border-emerald-200/70",
];

function getCompanyInitial(company: string | null, title: string): string {
  const source = (company || title || "N").trim();
  return source[0]?.toUpperCase() ?? "N";
}

function getAvatarTone(seed: string): string {
  let sum = 0;
  for (let i = 0; i < seed.length; i += 1) {
    sum += seed.charCodeAt(i);
  }
  return AVATAR_TONES[sum % AVATAR_TONES.length];
}

function getScoreTier(score: number): {
  label: string;
  strokeClass: string;
  badgeClass: string;
} {
  if (score >= 80) {
    return {
      label: "Strong fit",
      strokeClass: "text-teal-600",
      badgeClass: "bg-teal-50 text-teal-800 border-teal-200/80",
    };
  }
  if (score >= 60) {
    return {
      label: "Good fit",
      strokeClass: "text-sky-600",
      badgeClass: "bg-sky-50 text-sky-800 border-sky-200/80",
    };
  }
  return {
    label: "Fair fit",
    strokeClass: "text-slate-400",
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
  };
}

function ScoreRing({ score, strokeClass }: { score: number; strokeClass: string }) {
  const radius = 16;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="relative flex h-11 w-11 shrink-0 items-center justify-center">
      <svg className="h-11 w-11 -rotate-90" viewBox="0 0 40 40" aria-hidden="true">
        <circle
          cx="20"
          cy="20"
          r={radius}
          fill="none"
          strokeWidth="3"
          className="stroke-slate-100"
        />
        <circle
          cx="20"
          cy="20"
          r={radius}
          fill="none"
          strokeWidth="3"
          strokeLinecap="round"
          stroke="currentColor"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className={strokeClass}
        />
      </svg>
      <span className="absolute font-mono text-[11px] font-semibold text-slate-900">
        {score}%
      </span>
    </div>
  );
}

export function RecommendedSection({ jobs }: { jobs: RecommendedJob[] }) {
  if (jobs.length === 0) return null;

  return (
    <section aria-labelledby="recommended-heading" className="card-elevated overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-6 py-4">
        <div className="flex items-center gap-2.5">
          <h2 id="recommended-heading" className="text-base font-semibold tracking-tight text-slate-900">
            Recommended opportunities
          </h2>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">
            {jobs.length}
          </span>
        </div>

        <Link
          href="/recommended-jobs"
          className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 transition-colors duration-150 hover:text-teal-900"
        >
          View all
          <ArrowRight size={13} aria-hidden="true" />
        </Link>
      </div>

      <ul className="divide-y divide-slate-100">
        {jobs.map((job) => {
          const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
          const tier = getScoreTier(score);
          const initial = getCompanyInitial(job.company, job.title);
          const tone = getAvatarTone(job.company || job.title);

          return (
            <li
              key={job.id}
              className="flex items-center justify-between gap-4 px-6 py-4 transition-colors duration-150 hover:bg-slate-50/80"
            >
              <div className="flex min-w-0 items-center gap-3.5">
                <div
                  aria-hidden="true"
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border text-sm font-semibold ${tone}`}
                >
                  {initial}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-900">{job.title}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                    {job.company && (
                      <span className="inline-flex items-center gap-1 truncate">
                        <Building2 size={12} className="text-slate-400" aria-hidden="true" />
                        {job.company}
                      </span>
                    )}
                    {job.location && (
                      <span className="inline-flex items-center gap-1 truncate">
                        <MapPin size={12} className="text-slate-400" aria-hidden="true" />
                        {job.location}
                      </span>
                    )}
                    {!job.company && !job.location && <span>—</span>}
                  </div>
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-3">
                <span
                  className={`hidden rounded-full border px-2.5 py-0.5 text-[11px] font-semibold sm:inline-flex ${tier.badgeClass}`}
                >
                  {tier.label}
                </span>
                <ScoreRing score={score} strokeClass={tier.strokeClass} />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
