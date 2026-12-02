"use client";
import type { GameProps } from "@/controllers/games/types";
import { useFfFalle } from "@/controllers/games/useFfFalle";
import type { FfItem } from "@/models";

export default function FfFalleView(props: GameProps<FfItem>) {
  const g = useFfFalle(props);
  if (!g.item) return null;
  return (
    <div className="stage">
      <div className="muted small">{g.index + 1} / {g.total}</div>
      {g.sec > 0 && <div className="timer"><i style={{ width: `${g.timeLeft * 100}%` }} /></div>}
      <div className={`card ${g.shown === null ? "" : g.shown ? "flash-ok" : "flash-bad"}`} style={{ textAlign: "center", padding: "32px 16px" }}>
        <div className="big">{g.item.es}</div>
        <div style={{ fontSize: 22, marginTop: 8 }}>= {g.item.claim} ?</div>
        {g.shown !== null && <div style={{ marginTop: 16 }}><b className={g.shown ? "ok" : "bad"}>{g.shown ? "Richtig!" : "Leider nein."}</b> {g.item.es} = {g.item.truth}.<div className="muted small" style={{ marginTop: 6 }}>{g.item.explain}</div></div>}
      </div>
      {g.shown === null
        ? <div className="split"><button onClick={() => g.answer(true)}>✔ Stimmt</button><button onClick={() => g.answer(false)}>⚠ Falle!</button></div>
        : <button className="primary" onClick={g.next}>Weiter</button>}
    </div>
  );
}
