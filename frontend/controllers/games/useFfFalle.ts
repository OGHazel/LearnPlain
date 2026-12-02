"use client";
// Spiellogik False-Friend-Falle: Behauptung prüfen, danach Erklärung zeigen.
import { useRef, useState } from "react";
import type { Attempt, FfItem } from "@/models";
import { play } from "@/services/audio";
import type { GameProps } from "./types";
import { useTimer } from "./useTimer";

export function useFfFalle({ items, params, tier, onDone }: GameProps<FfItem>) {
  const [i, setI] = useState(0); const [shown, setShown] = useState<null | boolean>(null);
  const attempts = useRef<Attempt[]>([]); const t0 = useRef(Date.now());
  const item = items[i];
  const sec = tier === 1 ? 0 : (params.sec ?? 5);

  function answer(saysTrue: boolean | null) {
    if (shown !== null || !item) return;
    const ok = saysTrue === item.correct;
    attempts.current.push({ item_id: item.id, correct: ok, answer: saysTrue === null ? "" : saysTrue ? "stimmt" : "falle", ms: Date.now() - t0.current });
    setShown(ok); play(item.audio);
  }
  function next() {
    setShown(null); t0.current = Date.now();
    if (i + 1 >= items.length) onDone(attempts.current); else setI(i + 1);
  }
  const timeLeft = useTimer(shown !== null ? 0 : sec, i, () => answer(null));
  return { item, index: i, total: items.length, shown, sec, timeLeft, answer, next };
}
