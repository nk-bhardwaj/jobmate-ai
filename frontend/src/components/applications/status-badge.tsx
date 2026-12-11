import { STATUS_STYLES, type ApplicationStatus } from "./types";

export function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  const style = STATUS_STYLES[status];
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${style.badge}`}
    >
      {style.label}
    </span>
  );
}
