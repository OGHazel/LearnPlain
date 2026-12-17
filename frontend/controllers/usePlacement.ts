"use client";
// Einstufung: Schnelldurchlauf (15 Fragen) beim Start oder Wiederholung mit allen offenen Fragen.
// Jede Lektion entscheidet der Server einzeln.
import { useState } from "react";
import type { PlacementMode, PlacementQuestion, PlacementResult } from "@/models";
import * as learning from "@/services/learning";

export function usePlacement(mode: PlacementMode = "quick") {
  const [phase, setPhase] = useState<"intro" | "quiz" | "result">("intro");
  const [questions, setQuestions] = useState<PlacementQuestion[]>([]);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [picked, setPicked] = useState<number | null>(null);
  const [result, setResult] = useState<PlacementResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function begin() {
    setError(""); setBusy(true);
    try {
      const qs = await learning.placementQuestions(mode);
      setQuestions(qs); setAnswers([]);
      if (qs.length) setPhase("quiz"); else setError("Keine offenen Fragen: alle Lektionen sind gelernt oder erkannt.");
    }
    catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function submit(all: (number | null)[]) {
    setBusy(true); setError("");
    try {
      setResult(await learning.place(mode, Object.fromEntries(questions.map((q, k) => [q.id, all[k]]))));
      setPhase("result");
    }
    catch (e: any) {
      if (e.status === 409) { window.location.href = mode === "quick" ? "/" : "/start"; return; }
      setError(e.message);
    } finally { setBusy(false); }
  }
  function choose(k: number | null) {
    if (picked !== null || busy) return;
    setPicked(k ?? -1);
    setTimeout(() => {
      const next = [...answers, k];
      setAnswers(next); setPicked(null);
      if (next.length === questions.length) submit(next);
    }, 300);
  }
  const index = answers.length;
  return { phase, question: questions[index], index, total: questions.length, picked, result, error, busy, begin, choose,
           retry: () => submit(answers) };
}
