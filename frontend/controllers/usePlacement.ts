"use client";
// Begrüßung und Einstufung: 7 Fragen, die erste falsche bestimmt die Startlektion (bewertet der Server).
import { useState } from "react";
import type { PlacementQuestion, PlacementResult } from "@/models";
import * as learning from "@/services/learning";

export function usePlacement() {
  const [phase, setPhase] = useState<"intro" | "quiz" | "result">("intro");
  const [questions, setQuestions] = useState<PlacementQuestion[]>([]);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [picked, setPicked] = useState<number | null>(null);
  const [result, setResult] = useState<PlacementResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function begin() {
    setError(""); setBusy(true);
    try { setQuestions(await learning.placementQuestions()); setPhase("quiz"); }
    catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function submit(all: (number | null)[]) {
    setBusy(true); setError("");
    try { setResult(await learning.place(all)); setPhase("result"); }
    catch (e: any) {
      if (e.status === 409) { window.location.href = "/"; return; }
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
