export interface ResumeSummary {
  id: string;
  file_name: string;
  file_type: string;
  parse_status: string;
  created_at: string;
}

const STATUS_META: Record<string, { badgeClass: string; dotClass: string }> = {
  COMPLETED: {
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200/80",
    dotClass: "bg-emerald-500",
  },
  FAILED: {
    badgeClass: "bg-red-50 text-red-800 border-red-200/80",
    dotClass: "bg-red-500",
  },
  PROCESSING: {
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200/80",
    dotClass: "bg-amber-500",
  },
};

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function StatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? {
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
    dotClass: "bg-slate-400",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold tracking-wide uppercase ${meta.badgeClass}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dotClass}`} aria-hidden="true" />
      {status}
    </span>
  );
}

function getFileMeta(fileName: string, fileType: string): { label: string; badgeClass: string } {
  const lower = fileName.toLowerCase();
  if (fileType === "application/pdf" || lower.endsWith(".pdf")) {
    return { label: "PDF", badgeClass: "bg-rose-50 text-rose-700 border-rose-200/80" };
  }
  if (lower.endsWith(".docx")) {
    return { label: "DOCX", badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200/80" };
  }
  if (lower.endsWith(".doc")) {
    return { label: "DOC", badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200/80" };
  }
  return { label: "DOC", badgeClass: "bg-slate-100 text-slate-700 border-slate-200" };
}

export function FileTypeBadge({ fileName, fileType }: { fileName: string; fileType: string }) {
  const meta = getFileMeta(fileName, fileType);
  return (
    <div
      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border font-mono text-[10px] font-semibold ${meta.badgeClass}`}
    >
      {meta.label}
    </div>
  );
}
