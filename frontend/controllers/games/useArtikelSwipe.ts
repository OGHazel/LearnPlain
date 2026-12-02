"use client";
// Spiellogik Artikel-Swipe: links = el, rechts = la, Zeitdruck ab Stufe 2.
import { useEffect, useRef, useState } from "react";
import type { ArtikelItem, Attempt } from "@/models";
import { play } from "@/services/audio";
import type { GameProps } from "./types";
import { useTimer } from "./useTimer";

export function useArtikelSwipe({ items, params, tier, onDone }: GameProps<ArtikelItem>) {
  const [i, setI] = useState(0); const [dx, setDx] = useState(0);
  const [flash, setFlash] = useState<"" | "ok" | "bad">(""); const [locked, setLocked] = useState(false);
  const attempts = useRef<Attempt[]>([]); const dragStart = useRef(0); const t0 = useRef(Date.now());
  const item = items[i];
  const sec = tier === 1 ? 0 : (params.sec ?? 4);

  function answer(art: "el" | "la" | "") {
    if (locked || !item) return;
    setLocked(true);
    const ok = art === item.article;
    attempts.current.push({ item_id: item.id, correct: ok, answer: art, ms: Date.now() - t0.current });
    setFlash(ok ? "ok" : "bad"); play(item.audio);
    setTimeout(() => {
      setFlash(""); setDx(0); setLocked(false); t0.current = Date.now();
      if (i + 1 >= items.length) onDone(attempts.current); else setI(i + 1);
    }, ok ? 450 : 1100);
  }
  const timeLeft = useTimer(locked ? 0 : sec, i, () => answer(""));

  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "ArrowLeft") answer("el"); if (e.key === "ArrowRight") answer("la"); };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  });

  const drag = {
    start: (x: number) => { dragStart.current = x; },
    move: (x: number) => setDx(x - dragStart.current),
    end: () => { if (dx < -80) answer("el"); else if (dx > 80) answer("la"); else setDx(0); },
  };
  return { item, index: i, total: items.length, dx, flash, sec, timeLeft, answer, drag };
}
