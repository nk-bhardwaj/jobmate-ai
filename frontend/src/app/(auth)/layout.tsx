import type { ReactNode } from "react";
import { CheckCircle2, Sparkles } from "lucide-react";
import { BrandMark } from "../../components/ui/brand-mark";
import { siteConfig } from "../../config/site";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth-ambient flex flex-1 flex-col">
      {/* Subtle top navigation bar */}
      <header className="border-b border-slate-200/70 bg-white/70 px-6 py-3.5 backdrop-blur-md lg:px-12">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div className="flex items-center gap-2.5">
            <BrandMark className="h-7 w-7" />
            <span className="text-[17px] font-semibold tracking-tight text-slate-900">
              {siteConfig.name}
            </span>
            <span className="rounded-full border border-slate-200 bg-slate-100/80 px-2 py-0.5 font-mono text-[10px] font-medium text-slate-500">
              v{siteConfig.version}
            </span>
          </div>
          <span className="hidden items-center gap-1.5 rounded-full border border-teal-200/80 bg-teal-50/80 px-3 py-1 text-xs font-medium text-teal-800 sm:inline-flex">
            <span className="h-1.5 w-1.5 rounded-full bg-teal-600" aria-hidden="true" />
            Career Intelligence Platform
          </span>
        </div>
      </header>

      <main className="flex flex-1 items-center px-5 py-10 sm:px-8 lg:px-12 lg:py-16">
        <div className="mx-auto grid w-full max-w-6xl items-center gap-12 lg:grid-cols-12 lg:gap-16">
          {/* Product showcase column */}
          <section className="hidden lg:col-span-6 lg:block">
            <div className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-white px-3 py-1 text-xs font-medium text-teal-800 shadow-xs">
              <Sparkles size={13} className="text-teal-600" aria-hidden="true" />
              Evidence-based career discovery
            </div>

            <h1 className="mt-5 text-4xl leading-[1.15] font-semibold tracking-[-0.03em] text-slate-950 xl:text-[42px]">
              Turn your resume into continuous career intelligence.
            </h1>

            <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-slate-600">
              Northline parses your experience into a structured dossier, continuously scans
              verified sources, and ranks every opening by real skill alignment.
            </p>

            {/* Floating UI preview card */}
            <div className="mt-8 rounded-2xl border border-slate-200/90 bg-white/95 p-5 shadow-[0_12px_32px_-8px_rgba(15,23,42,0.08)]">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3.5">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-50 text-xs font-bold text-teal-700">
                    N
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      Senior Product Engineer
                    </p>
                    <p className="text-xs text-slate-500">Verified Discovery · San Francisco</p>
                  </div>
                </div>

                {/* Circular match indicator */}
                <div className="flex items-center gap-2 rounded-full bg-teal-50 px-3 py-1 text-teal-800">
                  <span className="font-mono text-xs font-semibold">94%</span>
                  <span className="text-[11px] font-medium">Match</span>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-1.5">
                {["TypeScript", "Distributed Systems", "Architecture", "React"].map((tag) => (
                  <span
                    key={tag}
                    className="rounded-lg border border-slate-200/80 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                  >
                    {tag}
                  </span>
                ))}
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 border-t border-slate-100 pt-3.5 text-xs text-slate-600">
                <div className="flex items-center gap-2">
                  <CheckCircle2 size={14} className="shrink-0 text-teal-600" aria-hidden="true" />
                  <span>Structured dossier parsed</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 size={14} className="shrink-0 text-teal-600" aria-hidden="true" />
                  <span>Automated discovery active</span>
                </div>
              </div>
            </div>
          </section>

          {/* Auth card column */}
          <section className="mx-auto w-full max-w-md lg:col-span-6 lg:max-w-none lg:pl-4">
            <div className="mx-auto w-full max-w-[430px]">{children}</div>
          </section>
        </div>
      </main>
    </div>
  );
}
