"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "../lib/auth/context";
import { BrandMark } from "../components/ui/brand-mark";

export default function Home() {
  const { isLoading, isAuthenticated } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isLoading) return;
    router.replace(isAuthenticated ? "/overview" : "/login");
  }, [isLoading, isAuthenticated, router]);

  return (
    <main className="auth-ambient flex flex-1 items-center justify-center p-6">
      <div className="flex flex-col items-center gap-3.5 text-center">
        <BrandMark className="h-10 w-10" />
        <div className="text-xs font-medium text-slate-600">
          <span>Initializing workspace…</span>
        </div>
      </div>
    </main>
  );
}
