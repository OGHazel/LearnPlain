// Kleiner Fetch-Wrapper: Session-Cookie, CSRF-Header, 401 -> Login.
export type Slot = { id: number; game: string; name: string; focus: string; tiers: number[]; auto: boolean; ready: boolean };
export type Cluster = { id: string; level: string; title: string; blocks: string[]; scenarios: { n: number; title: string }[]; word_count: number; slots: Slot[] };
export type Progress = { due: number; clusters: { id: string; words: number; seen: number; mastered: number; rounds: number }[] };

function csrf(): string {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const method = opts.method || "GET";
  if (method !== "GET" && !csrf()) await fetch("/api/auth/csrf", { credentials: "same-origin" });
  const res = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  });
  if (res.status === 401 && !path.startsWith("/auth/login")) {
    window.location.href = "/login";
    return new Promise<T>(() => {});   // Seite wechselt gleich, nichts weiter tun
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Fehler ${res.status}`);
  return data as T;
}

export function play(url?: string | null, rate = 1) {
  if (!url) return;
  const a = new Audio(url);
  a.playbackRate = rate;            // Tempo ändert der Browser, die Tonhöhe bleibt
  a.play().catch(() => {});
}
