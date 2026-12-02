"use client";
// Controller einer Spielrunde: Runde laden, Ergebnis senden, nochmal spielen.
import { useEffect, useRef, useState } from "react";
import type { Attempt, Round, RoundResult } from "@/models";
import { finishRound, startRound } from "@/services/games";

export function usePlay(slotId: string, tier: number) {
  const [round, setRound] = useState<Round | null>(null);
  const [result, setResult] = useState<(RoundResult & { attempts: Attempt[] }) | null>(null);
  const [run, setRun] = useState(0);
  const started = useRef(Date.now());

  useEffect(() => {
    setResult(null); setRound(null); started.current = Date.now();
    startRound(slotId, tier).then(setRound);
  }, [slotId, tier, run]);

  async function finish(attempts: Attempt[]) {
    const r = await finishRound(round!.session_id!, attempts, Date.now() - started.current);
    setResult({ ...r, attempts });
  }
  const wrongItems = round && result ? round.items.filter(it => result.wrong.includes(it.id)) : [];
  return { round, result, wrongItems, finish, again: () => setRun(run + 1) };
}
