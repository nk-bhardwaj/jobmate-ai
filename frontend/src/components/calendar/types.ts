export interface CalendarEvent {
  id: string;
  application_id: string;
  kind: "INTERVIEW" | "REMINDER";
  title: string;
  starts_at: string;
  duration_minutes: number;
  location: string | null;
  notes: string | null;
  synced_to_google: boolean;
  created_at: string;
  updated_at: string;
}

export interface CalendarConnectionStatus {
  connected: boolean;
  scope: string | null;
  connected_at: string | null;
  revoked_at: string | null;
}

/** Local datetime string for <input type="datetime-local"> in the user's zone. */
export function toLocalInput(value: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}T${pad(value.getHours())}:${pad(value.getMinutes())}`;
}

/** Convert a datetime-local value to the ISO instant the API expects. */
export function fromLocalInput(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}
