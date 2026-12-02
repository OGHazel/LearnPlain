"use client";
import { useRef, useState } from "react";
import { play } from "@/lib/api";
import type { GameProps, Result } from "@/app/play/[slot]/page";
import { useTimer } from "./useTimer";

// „la firma = Firma?“ – Stimmt oder Falle? Nach der Antwort kommt die Erklärung.
export default function FfFalle({ items, params, tier, onDone }: GameProps) {
  const [i, setI] = useState(0); const [shown, setShown] = useState<null | boolean>(null);
  const results = useRef<Result[]>([]); const t0 = useRef(Date.now());
  const it = items[i];
  const sec = tier === 1 ? 0 : (params.sec ?? 5);

  function answer(says: boolean | null) {
    if (shown !== null || !it) return;
    const ok = says === it.correct;
    results.current.push({ item_id: it.id, correct: ok, answer: says === null ? "" : says ? "stimmt" : "falle", ms: Date.now() - t0.current });
    setShown(ok); play(it.audio);
  }
  function next() {
    setShown(null); t0.current = Date.now();
    if (i + 1 >= items.length) onDone(results.current); else setI(i + 1);
  }
  const left = useTimer(shown !== null ? 0 : sec, i, () => answer(null));
  if (!it) return null;
  return (
    <div className="stage">
      <div className="muted small">{i + 1} / {items.length}</div>
      {sec > 0 && <div className="timer"><i style={{ width: `${left * 100}%` }} /></div>}
      <div className={`card ${shown === null ? "" : shown ? "flash-ok" : "flash-bad"}`} style={{ textAlign: "center", padding: "32px 16px" }}>
        <div className="big">{it.es}</div>
        <div style={{ fontSize: 22, marginTop: 8 }}>= {it.claim} ?</div>
        {shown !== null && <div style={{ marginTop: 16 }}><b className={shown ? "ok" : "bad"}>{shown ? "Richtig!" : "Leider nein."}</b> {it.es} = {it.truth}.<div className="muted small" style={{ marginTop: 6 }}>{it.explain}</div></div>}
      </div>
      {shown === null
        ? <div className="split"><button onClick={() => answer(true)}>✔ Stimmt</button><button onClick={() => answer(false)}>⚠ Falle!</button></div>
        : <button className="primary" onClick={next}>Weiter</button>}
    </div>
  );
}
