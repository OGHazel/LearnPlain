"use client";
// Tempo-Runde: 45 Sekunden, eine Auswahl nach der anderen, am Ende Treffer pro Minute im Vergleich.
import { useSpeed } from "@/controllers/useSpeed";

export default function SpeedView() {
  const g = useSpeed();
  return (
    <main>
      <div className="topbar"><a className="x" href="/fortschritt" aria-label="Zurück">✕</a><div className="dots"><span className="dot now">⚡ Tempo</span></div></div>
      {g.error && <div className="error" role="alert">{g.error}</div>}
      {!g.round && <>
        <h1 className="center">⚡ Tempo-Runde</h1>
        <p>45 Sekunden, so viele Aufgaben aus deinen gelernten Lektionen wie möglich. Nicht nachdenken, abrufen!</p>
        <button className="primary" onClick={g.begin}>Los</button>
      </>}
      {g.round && !g.result && g.item && <>
        <div className="row"><b className="grow">⏱️ {Math.max(0, g.left)} s</b><span className="muted">{g.done} beantwortet</span></div>
        <div className="bar"><div style={{ width: `${(100 * Math.max(0, g.left)) / g.round.seconds}%` }} /></div>
        <div className="prompt">{g.item.s}</div>
        {g.item.o.map((o, k) => <button key={`${g.done}-${k}`} className="btn" onClick={() => g.choose(k)}>{o}</button>)}
      </>}
      {g.round && !g.result && !g.item && <p className="center muted">Wird gewertet …</p>}
      {g.result && <>
        <div className="done-hero" aria-hidden>⚡</div>
        <h1 className="center">{g.result.per_min} pro Minute</h1>
        <p className="center">{g.result.correct} von {g.result.total} richtig.</p>
        <p className="center">{g.result.prev === null ? "Deine erste Marke." : g.result.per_min > g.result.prev ? "📈 Schneller als letztes Mal!" : "Tempo schwankt – das ist normal."}</p>
        <button className="primary" onClick={g.begin}>Nochmal</button>
        <a className="secondary" href="/fortschritt" style={{ textAlign: "center" }}>Zurück</a>
      </>}
    </main>
  );
}
