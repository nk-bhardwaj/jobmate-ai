const TOKEN_KEY = "northline_access_token";

/** sessionStorage in the browser; null during SSR or when storage is unavailable (e.g. blocked in private mode). */
function getStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

export function saveAccessToken(token: string): void {
  getStorage()?.setItem(TOKEN_KEY, token);
}

export function getAccessToken(): string | null {
  try {
    return getStorage()?.getItem(TOKEN_KEY) ?? null;
  } catch {
    return null;
  }
}

export function clearAccessToken(): void {
  getStorage()?.removeItem(TOKEN_KEY);
}
