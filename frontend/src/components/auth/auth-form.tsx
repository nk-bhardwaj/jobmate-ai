"use client";

import type { FormEvent } from "react";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2 } from "lucide-react";
import type { AuthMode } from "./auth-toggle";
import { PasswordInput, inputClass } from "./password-input";

export function AuthForm({
  mode,
  error,
  success,
  submitting,
  onSubmit,
}: {
  mode: AuthMode;
  error: string | null;
  success: string | null;
  submitting: boolean;
  onSubmit: (e: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <>
      {success && (
        <div
          role="status"
          className="mt-5 flex items-start gap-2.5 rounded-xl border border-teal-200 bg-teal-50 px-3.5 py-2.5 text-xs leading-relaxed text-teal-800"
        >
          <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-teal-600" aria-hidden="true" />
          <span>{success}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs leading-relaxed text-red-800"
        >
          <AlertCircle size={15} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={onSubmit} className="mt-6 flex flex-col gap-4">
        {mode === "signup" && (
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-slate-800">Full name</span>
            <input
              type="text"
              name="name"
              required
              autoComplete="name"
              placeholder="Jane Doe"
              className={inputClass}
            />
          </label>
        )}

        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-medium text-slate-800">Email address</span>
          <input
            type="email"
            name="email"
            required
            autoComplete="email"
            placeholder="name@company.com"
            className={inputClass}
          />
        </label>

        <label className="flex flex-col gap-1.5">
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-medium text-slate-800">Password</span>
            {mode === "signup" && (
              <span className="text-[11px] text-slate-400">Minimum 8 characters</span>
            )}
          </div>
          <PasswordInput
            name="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            minLength={mode === "signup" ? 8 : undefined}
            placeholder="Enter your password"
          />
        </label>

        {mode === "signup" && (
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-slate-800">Confirm password</span>
            <input
              type="password"
              name="confirm"
              required
              autoComplete="new-password"
              placeholder="Re-enter your password"
              className={inputClass}
            />
          </label>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="mt-2 inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 min-h-11 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? (
            <>
              <Loader2 size={15} className="animate-spin" aria-hidden="true" />
              {mode === "login" ? "Signing in…" : "Creating account…"}
            </>
          ) : (
            <>
              {mode === "login" ? "Sign in to workspace" : "Create account"}
              <ArrowRight size={15} aria-hidden="true" />
            </>
          )}
        </button>
      </form>
    </>
  );
}
