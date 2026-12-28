import type { AnswerResult, DecksOverview, DiscoverPage, FormsOverview, Garden, LookupResult, Simulation, SpeedResult, SpeedRound, TapResult, WordDetail, ScenarioDetail, ScenarioSummary, SessionKind, LearnSessionData, LessonStatus, PlacementMode, PlacementNext, PlacementResult, Today, VocabEntry, WordCard } from "@/models";
import { request } from "./http";
import { tempo } from "./tempo";

export const today = () => request<Today>("/learning/today");
export const lessons = () => request<LessonStatus[]>("/learning/lessons");
export const placementNext = (mode: PlacementMode, answers: Record<string, number | null>) =>
  request<PlacementNext>("/learning/placement/next", { method: "POST", body: { mode, answers } });
export const place = (mode: PlacementMode, answers: Record<string, number | null>) =>
  request<PlacementResult>("/learning/placement", { method: "POST", body: { mode, answers } });
export const repeatLesson = (id: string) => request<{ next: string | null }>(`/learning/lessons/${id}/repeat`, { method: "POST" });
export type StartOptions = { scenario?: string; code?: string; speak?: boolean; lesson?: string; words?: string[]; scope?: string; deck?: string };
export const startSession = (kind: SessionKind = "daily", options: StartOptions = {}) =>
  request<LearnSessionData>("/learning/sessions", { method: "POST", body: { kind, ...options } });
export function answerSpeech(id: number, index: number, wav: Blob) {
  const f = new FormData();
  f.append("index", String(index));
  f.append("audio", wav, "rec.wav");
  return request<AnswerResult>(`/learning/sessions/${id}/speech`, { method: "POST", body: f });
}
export const speedRound = () => request<SpeedRound>("/learning/speed", { method: "POST" });
export const finishSpeed = (id: number, answers: (number | null)[]) =>
  request<SpeedResult>(`/learning/speed/${id}`, { method: "POST", body: { answers } });
export const simulation = (days = 21) => request<Simulation>(`/learning/simulation?days=${days}`);
export const scenarios = () => request<ScenarioSummary[]>("/learning/scenarios");
export const scenario = (id: string) => request<ScenarioDetail>(`/learning/scenarios/${encodeURIComponent(id)}`);
export const getSession = (id: number) => request<LearnSessionData>(`/learning/sessions/${id}`);
export const answer = (id: number, index: number, value: Record<string, unknown>) =>
  request<AnswerResult>(`/learning/sessions/${id}/answers`, { method: "POST", body: { index, answer: value } });
export function vocab(params: { wt?: string; q?: string }) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]).toString();
  return request<VocabEntry[]>(`/learning/vocab${qs ? `?${qs}` : ""}`);
}
export function discover(p: { level: string; cluster: string; wt: string; q: string; fresh: boolean; offset: number }) {
  const { fresh, offset, ...text } = p;
  const qs = new URLSearchParams(Object.entries(text).filter(([, v]) => v));
  if (fresh) qs.set("new", "true");
  if (offset) qs.set("offset", String(offset));
  return request<DiscoverPage>(`/learning/discover?${qs}`);
}
export const rememberWords = (words: string[]) => request<{ added: number; known: number }>("/learning/vocab", { method: "POST", body: { words } });
export const forms = () => request<FormsOverview>("/learning/forms");
export const decks = () => request<DecksOverview>("/learning/decks");
export const garden = () => request<Garden>("/learning/garden");
export const searchWords = (q: string) => request<WordCard[]>(`/content/words?q=${encodeURIComponent(q)}`);

// Vorlesen: vorgerenderte Datei, sonst spanische Browserstimme. Bringt die Aufgabe keine Clip-Adresse mit,
// sucht der Server den Clip über den Text (gefundene merken; „kein Clip“ nicht, er kann noch gerendert werden).
const clipByText = new Map<string, string>();
async function clipFor(text: string): Promise<string | null> {
  const known = clipByText.get(text);
  if (known) return known;
  const url = await request<{ url: string | null }>(`/content/audio?text=${encodeURIComponent(text)}`, { redirectOn401: false })
    .then(r => r.url, () => null);
  if (url) clipByText.set(text, url);
  return url;
}

let playing: HTMLAudioElement | null = null;
// Wie viele Ausgaben gerade laufen (oder ihren Clip suchen); abgebrochene melden sich über `cancels` ab
let active = 0;
const cancels = new Set<() => void>();
function begin(): () => void {
  active++;
  let done = false;
  return () => { if (!done) { done = true; active--; } };
}
/** Endet bei Ende, Fehler oder Abbruch der Ausgabe und meldet sie dann ab. */
function untilEnd(attach: (res: () => void) => void): Promise<void> {
  const end = begin();
  return new Promise<void>(res => {
    const finish = () => { cancels.delete(finish); end(); res(); };
    cancels.add(finish);
    attach(finish);
  });
}
function stop() {
  playing?.pause(); playing = null;
  if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
  for (const f of [...cancels]) f();
}

/** Erfüllt, sobald eine kurze Weile nichts mehr vorgelesen wird, auch nicht zwischen zwei Sätzen. */
export function whenQuiet(pause = 250, max = 60_000): Promise<void> {
  const start = Date.now();
  let quietSince = 0;
  return new Promise(res => {
    const tick = () => {
      if (active) quietSince = 0; else if (!quietSince) quietSince = Date.now();
      if ((quietSince && Date.now() - quietSince >= pause) || Date.now() - start > max) return res();
      setTimeout(tick, 50);
    };
    tick();
  });
}

// Vor der ersten Eingabe darf eine Seite nichts abspielen (NotAllowedError): dann nachholen. Welche Eingabe zählt,
// entscheidet der Browser (Touch erst beim Loslassen, Escape gar nicht), darum bis zum Erfolg weiter versuchen.
const GESTURES = ["pointerdown", "pointerup", "click", "keydown"] as const;
function playOnGesture(a: HTMLAudioElement, failed: () => void) {
  const forget = () => { for (const g of GESTURES) window.removeEventListener(g, go); };
  const go = () => {
    if (playing !== a) return forget();   // inzwischen spricht etwas anderes
    a.play().then(forget, e => { if ((e as Error)?.name !== "NotAllowedError") { forget(); failed(); } });
  };
  for (const g of GESTURES) window.addEventListener(g, go);
}

/** Spielt den Text; immer nur eine Ausgabe gleichzeitig. Mit `wait` erst fertig, wenn er zu Ende gesprochen ist. */
export async function speak(text: string, audioUrl?: string | null, wait = false): Promise<void> {
  const searching = begin();     // schon während der Clip gesucht wird, gilt die App als „spricht“
  try {
    const url = audioUrl || await clipFor(text);
    stop();
    if (!url) return await speakBrowser(text, wait);
    const a = new Audio(url);
    a.playbackRate = tempo();
    playing = a;
    let end = () => {};
    const ended = untilEnd(done => { end = done; a.onended = done; a.onerror = done; });
    try { await a.play(); }
    catch (e) {   // Browserstimme nur, wenn der Clip selbst nicht geht
      if (playing !== a) end();   // inzwischen von einer neuen Ausgabe abgelöst
      else if ((e as Error)?.name === "NotAllowedError") playOnGesture(a, end);
      else { end(); return await speakBrowser(text, wait); }
    }
    if (wait) await ended;
  } finally { searching(); }
}

/** Spanische Stimme des Browsers: Spanien zuerst, sonst irgendeine spanische; sonst entscheidet der Browser. */
export function spanishVoice(voices: SpeechSynthesisVoice[]): SpeechSynthesisVoice | null {
  const es = voices.filter(v => v.lang.replace("_", "-").toLowerCase().startsWith("es"));
  return es.find(v => v.lang.replace("_", "-").toLowerCase() === "es-es") ?? es[0] ?? null;
}

function speakBrowser(text: string, wait: boolean): Promise<void> {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return Promise.resolve();
  const u = new SpeechSynthesisUtterance(text); u.lang = "es-ES"; u.rate = 0.9 * tempo();
  const v = spanishVoice(window.speechSynthesis.getVoices?.() ?? []);
  if (v) u.voice = v;
  const ended = untilEnd(done => { u.onend = done; u.onerror = done; });
  window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  return wait ? ended : Promise.resolve();
}

// Wort antippen
export const tapWord = (form: string) => request<TapResult>("/learning/taps", { method: "POST", body: { form } });
export const wordCard = (id: string) => request<WordDetail>(`/learning/vocab/${encodeURIComponent(id)}`);
export const lookup = (form: string) => request<LookupResult>(`/content/lookup?form=${encodeURIComponent(form)}`);
