"use client";
// Satzbau: erst Kacheln legen, dann denselben Satz aus dem Gedächtnis tippen.
import { useTextInput, useTiles } from "@/controllers/learn/taskState";
import { AccentBar, FeedbackBox, type TaskProps } from "./parts";

export default function OrderTask(p: TaskProps) {
  const it = p.item;
  const tiles = useTiles(it.tiles);
  const t = useTextInput();
  const phaseText = p.last?.feedback.next !== undefined || (p.last?.ok === false && !!p.last.feedback.exact && !p.last.done);
  async function checkTiles() {
    const r = await p.send({ tiles: tiles.words });
    if (r && !r.ok) tiles.reset();
  }
  return (
    <div>
      <div className="prompt">{it.de}</div>
      {!phaseText ? <>
        <div className="tiles" aria-label="Dein Satz">{tiles.built.map((k, j) => <button key={j} onClick={() => tiles.remove(j)}>{it.tiles[k]}</button>)}</div>
        <div className="tiles pool" aria-label="Wörter">{tiles.pool.map(k => <button key={k} onClick={() => tiles.add(k)}>{it.tiles[k]}</button>)}</div>
        <button className="primary" disabled={tiles.pool.length > 0 || p.busy} onClick={checkTiles}>Prüfen</button>
      </> : <form onSubmit={e => { e.preventDefault(); if (t.value.trim() && !p.last?.done) p.send({ text: t.value }); }}>
        <p className="muted">Jetzt ohne Kacheln: Tippe den Satz aus dem Gedächtnis.</p>
        <input ref={t.ref} type="text" autoFocus lang="es" autoComplete="off" aria-label="Satz tippen" value={t.value}
          disabled={!!p.last?.done} onChange={e => t.setValue(e.target.value)} />
        <AccentBar insert={t.insert} />
        {!p.last?.done && <button className="primary" disabled={!t.value.trim() || p.busy}>Prüfen (Enter)</button>}
      </form>}
      <FeedbackBox last={p.last} cont={p.cont} />
    </div>
  );
}
