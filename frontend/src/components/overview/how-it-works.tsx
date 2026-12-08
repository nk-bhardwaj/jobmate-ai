const STEPS = [
  { title: "Upload a resume", body: "Parsed into skills, roles, and experience." },
  { title: "Discovery runs", body: "Verified job sources scored against your dossier." },
  { title: "Review matches", body: "Save what interests you as new roles surface." },
];

export function HowItWorks() {
  return (
    <section>
      <p className="eyebrow text-muted">How it works</p>
      <ol className="mt-4 grid gap-x-10 gap-y-6 sm:grid-cols-3">
        {STEPS.map((step, index) => (
          <li key={step.title} className="border-t border-border pt-4">
            <span className="font-editorial text-2xl text-muted">
              {String(index + 1).padStart(2, "0")}
            </span>
            <p className="mt-1 font-medium text-foreground">{step.title}</p>
            <p className="mt-1 text-sm text-muted">{step.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
