"use client";
import { useMemo, useRef, useState } from "react";
import { play } from "@/lib/api";
import type { GameProps, Result } from "@/app/play/[slot]/page";

// Deutscher Satz oben, Kacheln antippen in die richtige Reihenfolge. Fallen-Kacheln gehören nicht hinein.
export default function Satzpuzzle({ items, onDone }: GameProps) {
  const [i, setI] = useState(0); const [picked, setPicked] = useState<number[]>([]);
  const [checked, setChecked] = useState<null | boolean>(null);
  const results = useRef<Result[]>([]); const t0 = useRef(Date.now());
  const it = items[i];
  const tiles: string[] = useMemo(() => it?.tiles ?? [], [it]);

  function check() {
    const ans = picked.map(k => tiles[k]);
    const ok = ans.map(s => s.toLowerCase()).join(" ") === it.solution.map((s: string) => s.toLowerCase()).join(" ");
    results.current.push({ item_id: it.id, correct: ok, answer: ans.join(" "), ms: Date.now() - t0.current });
    setChecked(ok); play(it.audio);
  }
  function next() {
    setPicked([]); setChecked(null); t0.current = Date.now();
    if (i + 1 >= items.length) onDone(results.current); else setI(i + 1);
  }
  if (!it) return null;
  return (
    <div className="stage">
      <div className="muted small">{i + 1} / {items.length}</div>
      <div className="card"><div className="muted small">Übersetze:</div><div style={{ fontSize: 20 }}>{it.de}</div></div>
      <div className={`answer tiles ${checked === null ? "" : checked ? "flash-ok" : "flash-bad"}`}>
        {picked.map((k, j) => <button key={j} className="tile" disabled={checked !== null} onClick={() => setPicked(picked.filter((_, x) => x !== j))}>{tiles[k]}</button>)}
        {picked.length > 0 && <span style={{ alignSelf: "center", fontSize: 20 }}>{it.end}</span>}
      </div>
      <div className="tiles">
        {tiles.map((t, k) => <button key={k} className="tile" disabled={picked.includes(k) || checked !== null} style={{ visibility: picked.includes(k) ? "hidden" : "visible" }} onClick={() => setPicked([...picked, k])}>{t}</button>)}
      </div>
      {checked === null
        ? <button className="primary" disabled={!picked.length} onClick={check}>Prüfen</button>
        : <><div><b className={checked ? "ok" : "bad"}>{checked ? "¡Correcto!" : "Richtig wäre:"}</b> {!checked && it.es}{checked && <span className="muted"> {it.es}</span>}</div>
           <button className="primary" onClick={next}>Weiter</button></>}
    </div>
  );
}
