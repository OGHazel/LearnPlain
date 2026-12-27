"use client";
// Einstufung: Schnelldurchlauf beim Start oder Wiederholung mit allen offenen Lektionen. Der Server gibt nach
// jeder Antwort die nächste Frage vor, weil davon abhängt, ob eine Lektion schon entschieden ist.
import { useState } from "react";
import type { PlacementMode, PlacementNext, PlacementResult } from "@/models";
import * as learning from "@/services/learning";

type Answers = Record<string, number | null>;
const SHOW_PICK_MS = 300;

export function usePlacement(mode: PlacementMode = "quick") {
  const [phase, setPhase] = useState<"intro" | "quiz" | "result">("intro");
  const [now, setNow] = useState<PlacementNext | null>(null);
  const [answers, setAnswers] = useState<Answers>({});
  const [picked, setPicked] = useState<number | null>(null);
  const [result, setResult] = useState<PlacementResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function advance(all: Answers) {
    setBusy(true); setError(""); setAnswers(all);
    try {
      const [n] = await Promise.all([learning.placementNext(mode, all), new Promise(r => setTimeout(r, SHOW_PICK_MS))]);
      if (n.question) { setNow(n); setPhase("quiz"); setPicked(null); }
      else if (!Object.keys(all).length) setError("Keine offenen Fragen: alle Lektionen sind gelernt oder erkannt.");
      else { setResult(await learning.place(mode, all)); setPhase("result"); }
    } catch (e: any) {
      if (e.status === 409) { window.location.href = mode === "quick" ? "/" : "/start"; return; }
      setError(e.message);
    } finally { setBusy(false); }
  }
  function choose(k: number | null) {
    if (picked !== null || busy || !now?.question) return;
    setPicked(k ?? -1);
    advance({ ...answers, [now.question.id]: k });
  }
  return { phase, now, picked, result, error, busy, begin: () => advance({}), choose, retry: () => advance(answers) };
}
