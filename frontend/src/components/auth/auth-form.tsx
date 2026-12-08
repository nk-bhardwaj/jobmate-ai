"use client";

import type { FormEvent } from "react";
import type { AuthMode } from "./auth-toggle";
import { PasswordInput, inputClass } from "./password-input";

export function AuthForm({
  mode,
  error,
  submitting,
  onSubmit,
}: {
  mode: AuthMode;
  error: string | null;
  submitting: boolean;
  onSubmit: (e: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <>
      {error && (
        <div
          role="alert"
          className="mt-4 border border-error bg-error-container px-3 py-2 text-on-error-container"
        >
          {error}
        </div>
      )}

      <form onSubmit={onSubmit} className="mt-6 flex flex-col gap-4">
        {mode === "signup" && (
          <label className="flex flex-col gap-1">
            <span className="eyebrow text-muted">Full name</span>
            <input type="text" name="name" required autoComplete="name" className={inputClass} />
          </label>
        )}

        <label className="flex flex-col gap-1">
          <span className="eyebrow text-muted">Email address</span>
          <input
            type="email"
            name="email"
            required
            autoComplete="email"
            placeholder="user@example.com"
            className={inputClass}
          />
        </label>

        <label className="flex flex-col gap-1">
          <span className="eyebrow text-muted">Password</span>
          <PasswordInput
            name="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            minLength={mode === "signup" ? 8 : undefined}
            placeholder="Enter your password"
          />
        </label>

        {mode === "signup" && (
          <label className="flex flex-col gap-1">
            <span className="eyebrow text-muted">Confirm password</span>
            <input
              type="password"
              name="confirm"
              required
              autoComplete="new-password"
              className={inputClass}
            />
          </label>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="mt-2 bg-primary px-4 py-2.5 font-medium text-on-primary transition-colors hover:bg-secondary disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting
            ? mode === "login"
              ? "Signing in…"
              : "Creating account…"
            : mode === "login"
              ? "Sign in to workspace"
              : "Create account"}
        </button>
      </form>
    </>
  );
}
