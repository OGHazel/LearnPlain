"use client";
import type { ArtikelItem, FfItem, GameItem, PuzzleItem, RoundResult } from "@/models";

function WrongItem({ game, it }: { game: string; it: GameItem }) {
  if (game === "artikel_swipe") { const a = it as ArtikelItem; return <>{a.article} {a.word} – {a.de}</>; }
  if (game === "ff_falle") { const f = it as FfItem; return <>{f.es} = {f.truth}. {f.explain}</>; }
  const p = it as PuzzleItem; return <>{p.es}<div className="muted">{p.de}</div></>;
}

export default function ResultView({ game, result, wrongItems, onAgain }:
  { game: string; result: RoundResult; wrongItems: GameItem[]; onAgain: () => void }) {
  const quote = result.correct / Math.max(1, result.total);
  return (
    <main>
      <h1>{quote === 1 ? "¡Perfecto!" : quote >= 0.7 ? "¡Muy bien!" : "¡Sigue así!"}</h1>
      <div className="big">{result.correct} / {result.total}</div>
      <div className="muted">Bestwert auf dieser Stufe: {result.best}</div>
      {wrongItems.length > 0 && <><h2>Nochmal ansehen</h2>
        {wrongItems.map(it => <div key={it.id} className="card small"><WrongItem game={game} it={it} /></div>)}</>}
      <div className="row" style={{ marginTop: 20 }}>
        <button className="primary" onClick={onAgain}>Nochmal</button>
        <button onClick={() => history.back()}>Zurück</button>
      </div>
    </main>
  );
}
