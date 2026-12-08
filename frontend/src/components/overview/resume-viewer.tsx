"use client";

import { useEffect } from "react";
import { ExternalLink, X } from "lucide-react";

export function ResumeViewer({
  name,
  url,
  onClose,
}: {
  name: string;
  url: string;
  onClose: () => void;
}) {
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex bg-foreground/60 p-3 md:p-6"
      role="dialog"
      aria-modal="true"
      aria-label={`Preview: ${name}`}
      onClick={onClose}
    >
      <div
        className="mx-auto flex h-full w-full max-w-5xl flex-col border border-border bg-surface"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-4 border-b border-border px-4 py-2.5">
          <p className="truncate text-sm font-medium text-foreground">{name}</p>
          <div className="flex shrink-0 items-center gap-1">
            <a
              href={url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-2 py-1 text-xs text-muted transition-colors hover:text-foreground"
            >
              <ExternalLink size={14} aria-hidden="true" />
              New tab
            </a>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close preview"
              className="p-1 text-muted transition-colors hover:text-foreground"
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>
        </div>
        <iframe src={url} title={name} className="min-h-0 flex-1 bg-background" />
      </div>
    </div>
  );
}
