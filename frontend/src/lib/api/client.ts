import { getAccessToken } from "../auth/token";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export type ApiMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ApiRequestOptions {
  method: ApiMethod;
  /** JSON-serializable request body. Omit for GET/DELETE. */
  body?: unknown;
  headers?: Record<string, string>;
}

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json();
    if (data && typeof data === "object") {
      const record = data as Record<string, unknown>;
      const value = record.detail ?? record.message ?? record.error;
      if (typeof value === "string" && value.length > 0) return value;
    }
  } catch {
    // non-JSON error body — fall through to the default message
  }
  return response.statusText || `Request failed with status ${response.status}`;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions): Promise<T> {
  const { method, body, headers } = options;
  const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? "";
  console.log("API BASE URL:", baseUrl);

  const token = getAccessToken();
  const response = await fetch(`${baseUrl}${path}`, {
    method,
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...headers,
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorMessage(response));
  }

  // Empty bodies (e.g. HTTP 204) resolve to null.
  const text = await response.text();
  return (text ? JSON.parse(text) : null) as T;
}
