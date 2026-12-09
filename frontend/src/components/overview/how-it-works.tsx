import { CheckSquare, Radar, UploadCloud } from "lucide-react";

const STEPS = [
  {
    title: "Upload a resume",
    body: "Parsed into structured skills, roles, and verified experience.",
    icon: UploadCloud,
    iconBg: "bg-teal-50 text-teal-700",
  },
  {
    title: "Discovery runs",
    body: "Verified job sources are continuously scored against your dossier.",
    icon: Radar,
    iconBg: "bg-teal-50 text-teal-700",
  },
  {
    title: "Review matches",
    body: "Inspect evidence-ranked roles and save opportunities as they surface.",
    icon: CheckSquare,
    iconBg: "bg-teal-50 text-teal-700",
  },
];

export function HowItWorks() {
  return (
    <section aria-labelledby="how-it-works-heading" className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 id="how-it-works-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
          From resume to matched jobs
        </h2>
        <span className="text-xs font-medium text-slate-500">3-step pipeline</span>
      </div>

      <ol className="card-elevated divide-y divide-slate-100 overflow-hidden">
        {STEPS.map((step, index) => {
          const Icon = step.icon;
          return (
            <li key={step.title} className="flex items-start gap-4 p-5">
              <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${step.iconBg}`}>
                <Icon size={17} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-900">
                  {step.title}
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-slate-500">
                    Step {index + 1}
                  </span>
                </p>
                <p className="mt-1 text-[13px] leading-relaxed text-slate-500">{step.body}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
