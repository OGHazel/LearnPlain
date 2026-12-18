import type { AnswerResult, LookupResult, Simulation, SpeedResult, SpeedRound, ScenarioDetail, ScenarioSummary, SessionKind, LearnSessionData, LessonStatus, PlacementMode, PlacementQuestion, PlacementResult, Today, VocabEntry, WordCard } from "@/models";
import { request } from "./http";
import { tempo } from "./tempo";

export const today = () => request<Today>("/learning/today");
export const lessons = () => request<LessonStatus[]>("/learning/lessons");
export const placementQuestions = (mode: PlacementMode) => request<PlacementQuestion[]>(`/learning/placement?mode=${mode}`);
export const place = (mode: PlacementMode, answers: Record<string, number | null>) =>
  request<PlacementResult>("/learning/placement", { method: "POST", body: { mode, answers } });
export const repeatLesson = (id: string) => request<{ next: string | null }>(`/learning/lessons/${id}/repeat`, { method: "POST" });
export const startSession = (kind: SessionKind = "daily", scenario = "", code = "", speak = false, lesson = "") =>
  request<LearnSessionData>("/learning/sessions", { method: "POST", body: { kind, scenario, code, speak, lesson } });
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
export const searchWords = (q: string) => request<WordCard[]>(`/content/words?q=${encodeURIComponent(q)}`);

// Vorlesen: vorgerenderte Datei, sonst spanische Browserstimme. Bringt die Aufgabe keine Clip-Adresse mit,
// sucht der Server den Clip über den Text (einmal je Text, danach aus dem Speicher).
const clipByText = new Map<string, string | null>();
async function clipFor(text: string): Promise<string | null> {
  if (!clipByText.has(text)) {
    const url = await request<{ url: string | null }>(`/content/audio?text=${encodeURIComponent(text)}`, { redirectOn401: false })
      .then(r => r.url, () => null);
    clipByText.set(text, url);
  }
  return clipByText.get(text) ?? null;
}

let playing: HTMLAudioElement | null = null;
function stop() {
  playing?.pause(); playing = null;
  if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
}

/** Spielt den Text; immer nur eine Ausgabe gleichzeitig. Mit `wait` erst fertig, wenn er zu Ende gesprochen ist. */
export async function speak(text: string, audioUrl?: string | null, wait = false): Promise<void> {
  const url = audioUrl || await clipFor(text);
  stop();
  if (!url) return speakBrowser(text, wait);
  const a = new Audio(url);
  a.playbackRate = tempo();
  playing = a;
  const ended = new Promise<void>(res => { a.onended = () => res(); a.onerror = () => res(); });
  try { await a.play(); } catch { return speakBrowser(text, wait); }
  if (wait) await ended;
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
  const ended = new Promise<void>(res => { u.onend = () => res(); u.onerror = () => res(); });
  window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  return wait ? ended : Promise.resolve();
}

// Wort antippen
export const lookup = (form: string) => request<LookupResult>(`/content/lookup?form=${encodeURIComponent(form)}`);
