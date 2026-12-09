export interface ResumeSummary {
  id: string;
  file_name: string;
  file_type: string;
  parse_status: string;
  created_at: string;
}

const STATUS_META: Record<string, { textClass: string; dotClass: string }> = {
  COMPLETED: { textClass: "text-teal-700", dotClass: "bg-teal-500" },
  FAILED: { textClass: "text-red-700", dotClass: "bg-red-500" },
  PROCESSING: { textClass: "text-amber-700", dotClass: "bg-amber-500" },
};

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function StatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? { textClass: "text-slate-700", dotClass: "bg-slate-400" };

  return (
    <span className={`inline-flex items-center gap-1.5 text-[11px] font-medium ${meta.textClass}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dotClass}`} aria-hidden="true" />
      {status}
    </span>
  );
}

function getFileMeta(fileName: string, fileType: string): { label: string; badgeClass: string } {
  const lower = fileName.toLowerCase();
  if (fileType === "application/pdf" || lower.endsWith(".pdf")) {
    return { label: "PDF", badgeClass: "bg-teal-50 text-teal-700 border-teal-200/80" };
  }
  if (lower.endsWith(".docx")) {
    return { label: "DOCX", badgeClass: "bg-slate-100 text-slate-800 border-slate-200" };
  }
  if (lower.endsWith(".doc")) {
    return { label: "DOC", badgeClass: "bg-slate-100 text-slate-800 border-slate-200" };
  }
  return { label: "DOC", badgeClass: "bg-slate-100 text-slate-800 border-slate-200" };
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
