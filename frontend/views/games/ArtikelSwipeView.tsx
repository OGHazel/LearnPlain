"use client";
import type { GameProps } from "@/controllers/games/types";
import { useArtikelSwipe } from "@/controllers/games/useArtikelSwipe";
import type { ArtikelItem } from "@/models";

export default function ArtikelSwipeView(props: GameProps<ArtikelItem>) {
  const g = useArtikelSwipe(props);
  if (!g.item) return null;
  return (
    <div className="stage">
      <div className="muted small">{g.index + 1} / {g.total}</div>
      {g.sec > 0 && <div className="timer"><i style={{ width: `${g.timeLeft * 100}%` }} /></div>}
      <div className={`card swipe ${g.flash ? "flash-" + g.flash : ""}`} style={{ transform: `translateX(${g.dx}px) rotate(${g.dx / 25}deg)` }}
        onPointerDown={e => { g.drag.start(e.clientX); (e.target as HTMLElement).setPointerCapture(e.pointerId); }}
        onPointerMove={e => { if (e.buttons) g.drag.move(e.clientX); }}
        onPointerUp={g.drag.end}>
        {g.item.emoji && <div style={{ fontSize: 40 }}>{g.item.emoji}</div>}
        <div className="big">{g.flash ? `${g.item.article} ${g.item.word}` : g.item.word}</div>
        <div className="muted">{g.item.de}</div>
      </div>
      <div className="split"><button onClick={() => g.answer("el")}>← el</button><button onClick={() => g.answer("la")}>la →</button></div>
    </div>
  );
}
