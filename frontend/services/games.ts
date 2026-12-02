import type { Attempt, Round, RoundResult } from "@/models";
import { request } from "./http";

export const startRound = (slotId: string | number, tier: number) =>
  request<Round>(`/games/slots/${slotId}/round?tier=${tier}`, { method: "POST" });
export const finishRound = (sessionId: number, attempts: Attempt[], durationMs: number) =>
  request<RoundResult>(`/games/sessions/${sessionId}/finish`, { method: "POST", body: { attempts, duration_ms: durationMs } });
