"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Lock } from "lucide-react";
import { ApiError } from "../../lib/api/client";
import { useAuth } from "../../lib/auth/context";
import { AuthToggle, type AuthMode } from "./auth-toggle";
import { AuthForm } from "./auth-form";

export function AuthCard({ initialMode }: { initialMode: AuthMode }) {
  const { login, register, isLoading, isAuthenticated } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Already signed in (e.g. restored token) — skip the form.
  useEffect(() => {
    if (!isLoading && isAuthenticated) router.replace("/overview");
  }, [isLoading, isAuthenticated, router]);

  function switchMode(next: AuthMode) {
    if (next !== mode) {
      setMode(next);
      setError(null);
    }
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const email = String(data.get("email") ?? "");
    const password = String(data.get("password") ?? "");

    if (mode === "signup") {
      const name = String(data.get("name") ?? "");
      const confirm = String(data.get("confirm") ?? "");
      if (password !== confirm) {
        setError("Passwords do not match.");
        return;
      }
      setError(null);
      setSubmitting(true);
      try {
        await register(name, email, password);
        router.push("/login");
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
        setSubmitting(false);
      }
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      router.push("/overview");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setSubmitting(false);
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-[0_12px_36px_-8px_rgba(15,23,42,0.08)]">
      <div className="p-7 sm:p-8">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-950">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </h2>
          <p className="mt-1.5 text-sm text-slate-500">
            {mode === "login"
              ? "Sign in to access your resume dossiers and matches."
              : "Set up your Northline workspace in seconds."}
          </p>
        </div>

        <div className="mt-6">
          <AuthToggle mode={mode} onChange={switchMode} />
        </div>

        <AuthForm mode={mode} error={error} submitting={submitting} onSubmit={handleSubmit} />
      </div>

      <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/70 px-7 py-3 text-xs text-slate-500 sm:px-8">
        <span className="inline-flex items-center gap-1.5">
          <Lock size={12} className="text-teal-700" aria-hidden="true" />
          Encrypted session
        </span>
        <span className="font-medium text-slate-600">Northline</span>
      </div>
    </div>
  );
}
