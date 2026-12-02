"use client";
import type { GameProps } from "@/controllers/games/types";
import { useSatzpuzzle } from "@/controllers/games/useSatzpuzzle";
import type { PuzzleItem } from "@/models";

export default function SatzpuzzleView(props: GameProps<PuzzleItem>) {
  const g = useSatzpuzzle(props);
  if (!g.item) return null;
  return (
    <div className="stage">
      <div className="muted small">{g.index + 1} / {g.total}</div>
      <div className="card"><div className="muted small">Übersetze:</div><div style={{ fontSize: 20 }}>{g.item.de}</div></div>
      <div className={`answer tiles ${g.checked === null ? "" : g.checked ? "flash-ok" : "flash-bad"}`}>
        {g.picked.map((k, j) => <button key={j} className="tile" disabled={g.checked !== null} onClick={() => g.unpick(j)}>{g.tiles[k]}</button>)}
        {g.picked.length > 0 && <span style={{ alignSelf: "center", fontSize: 20 }}>{g.item.end}</span>}
      </div>
      <div className="tiles">
        {g.tiles.map((t, k) => <button key={k} className="tile" disabled={g.picked.includes(k) || g.checked !== null}
          style={{ visibility: g.picked.includes(k) ? "hidden" : "visible" }} onClick={() => g.pick(k)}>{t}</button>)}
      </div>
      {g.checked === null
        ? <button className="primary" disabled={!g.picked.length} onClick={g.check}>Prüfen</button>
        : <><div><b className={g.checked ? "ok" : "bad"}>{g.checked ? "¡Correcto!" : "Richtig wäre:"}</b> <span className={g.checked ? "muted" : ""}>{g.item.es}</span></div>
           <button className="primary" onClick={g.next}>Weiter</button></>}
    </div>
  );
}
