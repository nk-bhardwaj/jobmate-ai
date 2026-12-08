"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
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
    <div className="border border-border bg-surface">
      <div className="p-8">
        <p className="eyebrow text-muted">Workspace access</p>
        <h1 className="editorial-heading mt-2">{mode === "login" ? "Sign in" : "Register"}</h1>
        <p className="mt-3 text-muted">
          {mode === "login"
            ? "Access your resume dossiers, discovery runs, and evaluated job recommendations."
            : "Create your Northline profile and start building your dossier."}
        </p>

        <div className="mt-6">
          <AuthToggle mode={mode} onChange={switchMode} />
        </div>

        <AuthForm mode={mode} error={error} submitting={submitting} onSubmit={handleSubmit} />
      </div>

      <div className="flex items-center justify-between border-t border-border px-8 py-3 font-mono text-[11px] text-muted">
        <span>Private session</span>
        <span>Northline</span>
      </div>
    </div>
  );
}
