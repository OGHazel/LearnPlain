import type { AnswerResult, LearnSessionData, LessonStatus, PlacementQuestion, PlacementResult, Today, VocabEntry, WordCard } from "@/models";
import { request } from "./http";

export const today = () => request<Today>("/learning/today");
export const lessons = () => request<LessonStatus[]>("/learning/lessons");
export const placementQuestions = () => request<PlacementQuestion[]>("/learning/placement");
export const place = (answers: (number | null)[]) => request<PlacementResult>("/learning/placement", { method: "POST", body: { answers } });
export const startSession = () => request<LearnSessionData>("/learning/sessions", { method: "POST" });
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
  if (audioUrl) { const a = new Audio(audioUrl); a.play().catch(() => speakBrowser(text)); return; }
  speakBrowser(text);
}
function speakBrowser(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text); u.lang = "es-ES"; u.rate = 0.9;
  window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
}
