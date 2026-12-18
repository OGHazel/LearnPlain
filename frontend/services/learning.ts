import type { AnswerResult, Simulation, SpeedResult, SpeedRound, ScenarioDetail, ScenarioSummary, SessionKind, LearnSessionData, LessonStatus, PlacementMode, PlacementQuestion, PlacementResult, Today, VocabEntry, WordCard } from "@/models";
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

// Vorlesen: vorgerenderte Datei, sonst Browserstimme (spanisch)
export function speak(text: string, audioUrl?: string | null) {
  if (audioUrl) { const a = new Audio(audioUrl); a.playbackRate = tempo(); a.play().catch(() => speakBrowser(text)); return; }
  speakBrowser(text);
}
function speakBrowser(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text); u.lang = "es-ES"; u.rate = 0.9 * tempo();
  window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
}
