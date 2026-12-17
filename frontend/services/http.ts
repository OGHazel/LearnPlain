// Gemeinsamer HTTP-Zugang: Session-Cookie, CSRF-Header, 401 -> Login.
function csrf(): string {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export async function request<T>(path: string, opts: { method?: string; body?: unknown; redirectOn401?: boolean } = {}): Promise<T> {
  const method = opts.method || "GET";
  if (method !== "GET" && !csrf()) await fetch("/api/auth/csrf", { credentials: "same-origin" });
  const form = opts.body instanceof FormData;   // Aufnahmen: multipart, Content-Type setzt der Browser
  const res = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    headers: form ? { "X-CSRFToken": csrf() } : { "Content-Type": "application/json", "X-CSRFToken": csrf() },
    body: opts.body === undefined ? undefined : form ? (opts.body as FormData) : JSON.stringify(opts.body),
  });
  if (res.status === 401 && opts.redirectOn401 !== false) {
    window.location.href = "/login";
    return new Promise<T>(() => {});   // Seite wechselt gleich, nichts weiter tun
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.detail || `Fehler ${res.status}`, res.status);
  return data as T;
}
