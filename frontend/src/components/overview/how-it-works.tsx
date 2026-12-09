const STEPS = [
  {
    title: "Upload a resume",
    body: "Parsed into structured skills, roles, and verified experience.",
  },
  {
    title: "Discovery runs",
    body: "Verified job sources are continuously scored against your dossier.",
  },
  {
    title: "Review matches",
    body: "Inspect evidence-ranked roles and save opportunities as they surface.",
  },
];

export function HowItWorks() {
  return (
    <section aria-labelledby="how-it-works-heading" className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between">
        <h2 id="how-it-works-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
          From resume to matched jobs
        </h2>
        <span className="text-xs text-slate-400">3 steps</span>
      </div>

      <ol className="divide-y divide-slate-100 border-y border-slate-100">
        {STEPS.map((step, index) => (
          <li key={step.title} className="flex items-baseline gap-5 py-4">
            <span className="shrink-0 font-mono text-xs text-slate-400">
              {String(index + 1).padStart(2, "0")}
            </span>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-black">{step.title}</p>
              <p className="mt-1 text-[13px] leading-relaxed text-slate-600">{step.body}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
