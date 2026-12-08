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
    iconBg: "bg-sky-50 text-sky-700",
  },
  {
    title: "Review matches",
    body: "Inspect evidence-ranked roles and save opportunities as they surface.",
    icon: CheckSquare,
    iconBg: "bg-indigo-50 text-indigo-700",
  },
];

export function HowItWorks() {
  return (
    <section aria-labelledby="how-it-works-heading" className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 id="how-it-works-heading" className="text-base font-semibold tracking-tight text-slate-900">
          How it works
        </h2>
        <span className="text-xs font-medium text-slate-500">3-step pipeline</span>
      </div>

      <ol className="grid gap-4 sm:grid-cols-3">
        {STEPS.map((step, index) => {
          const Icon = step.icon;
          return (
            <li key={step.title} className="card-elevated p-5">
              <div className="flex items-center justify-between">
                <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${step.iconBg}`}>
                  <Icon size={17} aria-hidden="true" />
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-slate-500">
                  Step {index + 1}
                </span>
              </div>
              <p className="mt-4 text-sm font-semibold text-slate-900">{step.title}</p>
              <p className="mt-1 text-[13px] leading-relaxed text-slate-500">{step.body}</p>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
