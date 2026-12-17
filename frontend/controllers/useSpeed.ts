"use client";
// Tempo-Runde: 45 Sekunden so viele schnelle Auswahl-Aufgaben wie möglich. Gewertet wird auf dem Server.
import { useEffect, useRef, useState } from "react";
import type { SpeedResult, SpeedRound } from "@/models";
import * as learning from "@/services/learning";

export function useSpeed() {
  const [round, setRound] = useState<SpeedRound | null>(null);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [left, setLeft] = useState(0);
  const [result, setResult] = useState<SpeedResult | null>(null);
  const [error, setError] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const sent = useRef(false);
  const latest = useRef<(number | null)[]>([]);

  async function begin() {
    setError(""); setResult(null); setAnswers([]); latest.current = []; sent.current = false;
    try {
      const r = await learning.speedRound();
      setRound(r); setLeft(r.seconds);
      timer.current = setInterval(() => setLeft(s => s - 1), 1000);
    } catch (e: any) { setError(e.message); }
  }
  async function finish() {
    if (!round || sent.current) return;
    sent.current = true;
    if (timer.current) clearInterval(timer.current);
    try { setResult(await learning.finishSpeed(round.id, latest.current)); } catch (e: any) { setError(e.message); }
  }
  useEffect(() => { if (round && left <= 0 && !result) finish(); });   // Zeit abgelaufen
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);

  function choose(k: number) {
    if (!round || left <= 0 || sent.current) return;
    const next = [...latest.current, k];
    latest.current = next; setAnswers(next);
    if (next.length >= round.items.length) finish();
  }
  const item = round && !result ? round.items[answers.length] : undefined;
  return { round, item, done: answers.length, left, result, error, begin, choose };
}
