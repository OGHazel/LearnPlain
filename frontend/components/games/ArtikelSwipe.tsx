"use client";
import { useEffect, useRef, useState } from "react";
import { play } from "@/lib/api";
import type { GameProps, Result } from "@/app/play/[slot]/page";
import { useTimer } from "./useTimer";

// Nomen erscheint, nach links wischen = el, nach rechts = la (oder Tasten ←/→, oder Buttons).
export default function ArtikelSwipe({ items, params, tier, onDone }: GameProps) {
  const [i, setI] = useState(0); const [dx, setDx] = useState(0);
  const [flash, setFlash] = useState<"" | "ok" | "bad">(""); const [locked, setLocked] = useState(false);
  const results = useRef<Result[]>([]); const start = useRef(0); const t0 = useRef(Date.now());
  const it = items[i];
  const sec = tier === 1 ? 0 : (params.sec ?? 4);

  function answer(art: "el" | "la" | "") {
    if (locked || !it) return;
    setLocked(true);
    const ok = art === it.article;
    results.current.push({ item_id: it.id, correct: ok, answer: art, ms: Date.now() - t0.current });
    setFlash(ok ? "ok" : "bad"); play(it.audio);
    setTimeout(() => {
      setFlash(""); setDx(0); setLocked(false); t0.current = Date.now();
      if (i + 1 >= items.length) onDone(results.current); else setI(i + 1);
    }, ok ? 450 : 1100);
  }
  const left = useTimer(locked ? 0 : sec, i, () => answer(""));

  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "ArrowLeft") answer("el"); if (e.key === "ArrowRight") answer("la"); };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  });

  if (!it) return null;
  return (
    <div className="stage">
      <div className="muted small">{i + 1} / {items.length}</div>
      {sec > 0 && <div className="timer"><i style={{ width: `${left * 100}%` }} /></div>}
      <div className={`card swipe ${flash ? "flash-" + flash : ""}`} style={{ transform: `translateX(${dx}px) rotate(${dx / 25}deg)` }}
        onPointerDown={e => { start.current = e.clientX; (e.target as HTMLElement).setPointerCapture(e.pointerId); }}
        onPointerMove={e => { if (e.buttons) setDx(e.clientX - start.current); }}
        onPointerUp={() => { if (dx < -80) answer("el"); else if (dx > 80) answer("la"); else setDx(0); }}>
        {it.emoji && <div style={{ fontSize: 40 }}>{it.emoji}</div>}
        <div className="big">{flash ? `${it.article} ${it.word}` : it.word}</div>
        <div className="muted">{it.de}</div>
      </div>
      <div className="split"><button onClick={() => answer("el")}>← el</button><button onClick={() => answer("la")}>la →</button></div>
    </div>
  );
}
