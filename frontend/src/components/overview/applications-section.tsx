import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { ApplicationStats } from "./stats-types";

const STAGES = [
  { key: "saved", label: "Saved", bar: "bg-slate-300", dot: "bg-slate-400" },
  { key: "applied", label: "Applied", bar: "bg-sky-400", dot: "bg-sky-500" },
  { key: "interview", label: "Interview", bar: "bg-amber-400", dot: "bg-amber-500" },
  { key: "offer", label: "Offer", bar: "bg-teal-500", dot: "bg-teal-600" },
  { key: "rejected", label: "Rejected", bar: "bg-red-300", dot: "bg-red-400" },
] as const;

export function ApplicationsSection({ stats }: { stats: ApplicationStats }) {
  const total = stats.total;
  const active = stats.applied + stats.interview + stats.offer;

  return (
    <section aria-labelledby="applications-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex items-baseline gap-2">
          <h2
            id="applications-heading"
            className="text-lg leading-tight font-semibold tracking-tight text-black"
          >
            Application pipeline
          </h2>
          <span className="font-mono text-xs text-slate-500">{total}</span>
        </div>
        <Link
          href="/applications"
          className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 transition-colors hover:text-teal-900"
        >
          Open tracker
          <ArrowRight size={12} aria-hidden="true" />
        </Link>
      </div>

      {total === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
          <p className="text-sm text-slate-700">
            Nothing tracked yet. Save a recommended job to start following each application here.
          </p>
          <Link
            href="/jobs"
            className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900"
          >
            Browse recommended jobs
            <ArrowRight size={12} aria-hidden="true" />
          </Link>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-sm text-slate-700">
              <span className="font-mono text-2xl font-semibold text-black">{active}</span>{" "}
              of {total} currently in progress
            </p>
            <p className="text-xs text-slate-600">
              {stats.offer} offer{stats.offer === 1 ? "" : "s"} · {stats.interview} interview
              {stats.interview === 1 ? "" : "s"}
            </p>
          </div>

          {/* One stacked bar: every stage is a segment sized by its real count. */}
          <div
            className="mt-4 flex h-3 w-full overflow-hidden rounded-full bg-slate-100"
            role="img"
            aria-label={STAGES.map((s) => `${s.label}: ${stats[s.key]}`).join(", ")}
          >
            {STAGES.map((stage) =>
              stats[stage.key] > 0 ? (
                <span
                  key={stage.key}
                  className={`block h-full ${stage.bar}`}
                  style={{ width: `${(stats[stage.key] / total) * 100}%` }}
                  title={`${stage.label}: ${stats[stage.key]}`}
                />
              ) : null,
            )}
          </div>

          <ul className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-5">
            {STAGES.map((stage) => (
              <li key={stage.key}>
                <div className="flex items-center gap-1.5 text-xs text-slate-600">
                  <span className={`h-2 w-2 rounded-full ${stage.dot}`} aria-hidden="true" />
                  {stage.label}
                </div>
                <p className="mt-0.5 font-mono text-lg leading-tight font-semibold text-black tabular-nums">
                  {stats[stage.key]}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
