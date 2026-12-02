"use client";
// Spiellogik Satzpuzzle: Kacheln in Reihenfolge legen, Fallen-Kacheln gehören nicht hinein.
import { useRef, useState } from "react";
import type { Attempt, PuzzleItem } from "@/models";
import { play } from "@/services/audio";
import type { GameProps } from "./types";

export function useSatzpuzzle({ items, onDone }: GameProps<PuzzleItem>) {
  const [i, setI] = useState(0); const [picked, setPicked] = useState<number[]>([]);
  const [checked, setChecked] = useState<null | boolean>(null);
  const attempts = useRef<Attempt[]>([]); const t0 = useRef(Date.now());
  const item = items[i];
  const tiles = item?.tiles ?? [];

  const pick = (k: number) => setPicked([...picked, k]);
  const unpick = (j: number) => setPicked(picked.filter((_, x) => x !== j));

  function check() {
    const ans = picked.map(k => tiles[k]);
    const norm = (a: string[]) => a.map(s => s.toLowerCase()).join(" ");
    const ok = norm(ans) === norm(item.solution);
    attempts.current.push({ item_id: item.id, correct: ok, answer: ans.join(" "), ms: Date.now() - t0.current });
    setChecked(ok); play(item.audio);
  }
  function next() {
    setPicked([]); setChecked(null); t0.current = Date.now();
    if (i + 1 >= items.length) onDone(attempts.current); else setI(i + 1);
  }
  return { item, index: i, total: items.length, tiles, picked, checked, pick, unpick, check, next };
}
