export const APPLICATION_STATUSES = [
  "SAVED",
  "APPLIED",
  "INTERVIEW",
  "REJECTED",
  "OFFER",
] as const;

export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];

export const STATUS_STYLES: Record<ApplicationStatus, { label: string; badge: string }> = {
  SAVED: { label: "Saved", badge: "border-slate-200 bg-slate-50 text-slate-800" },
  APPLIED: { label: "Applied", badge: "border-sky-200 bg-sky-50 text-sky-800" },
  INTERVIEW: { label: "Interview", badge: "border-amber-200 bg-amber-50 text-amber-800" },
  REJECTED: { label: "Rejected", badge: "border-red-200 bg-red-50 text-red-800" },
  OFFER: { label: "Offer", badge: "border-teal-200 bg-teal-50 text-teal-800" },
};

export interface ApplicationJob {
  id: string;
  title: string;
  company: string | null;
  location: string | null;
  employment_type: string;
  application_url: string;
  posted_at: string | null;
}

export interface Application {
  id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  notes: string | null;
  application_url: string;
  created_at: string;
  updated_at: string;
  job: ApplicationJob;
}

export interface ApplicationList {
  items: Application[];
  total: number;
  stats: Record<string, number>;
}
