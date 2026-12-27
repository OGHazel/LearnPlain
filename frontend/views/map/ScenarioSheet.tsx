"use client";
// Bogen zu einem Szenario: Einheiten, Wort-Bereitschaft, Start oder erst Wörter üben.
import { learnHref, needsPrep } from "@/controllers/useScenarios";
import type { MissingWord, ScenarioDetail } from "@/models";

export function ReadyBar({ w }: { w: ScenarioDetail["words"] }) {
  const pct = (n: number) => `${(100 * n) / Math.max(1, w.total)}%`;
  return <>
    <div className="rbar" aria-hidden><div style={{ width: pct(w.ok), background: "#5cb270" }} /><div style={{ width: pct(w.prac), background: "#f0c36b" }} /></div>
    <div className="small">Du kennst <b>{w.ok + w.prac} von {w.total}</b> Wörtern in diesem Szenario.</div>
    <div className="muted small">🟢 {w.ok} sitzen · 🟡 {w.prac} zu üben · ⚪ {w.miss} fehlen{w.key_miss > 0 && `, davon ${w.key_miss} wichtige`}</div>
  </>;
}

const Missing = ({ words }: { words: MissingWord[] }) => (
  <div className="chips">{words.map(m => <span key={m.id} className="chip">{m.es} <span className="muted small">{m.de}</span></span>)}</div>);

export default function ScenarioSheet({ s, close }: { s: ScenarioDetail; close: () => void }) {
  // geschafft heißt nicht zwingend „alles gespielt“: ein später ergänztes Lesen (Aufgabe 9) ist noch offen
  const all = s.unit >= s.units.length;
  const unit = all ? 0 : s.unit;
  const prep = needsPrep(s);
  return (
    <div className="sheet-bg" role="dialog" aria-modal="true" aria-labelledby="sc-title" onClick={close}>
      <div className="sheet" onClick={e => e.stopPropagation()}>
        <div style={{ fontSize: 34 }} aria-hidden>{s.emoji}</div>
        <h2 id="sc-title">{s.title}</h2>
        <p className="muted">{s.can}</p>
        <ol className="units">
          {s.units.map((u, k) => <li key={u} className={k < s.unit ? "done" : k === unit ? "now" : ""}>
            {k < s.unit ? "✅" : k === unit ? "▶️" : "◽"} {u}</li>)}
        </ol>
        <ReadyBar w={s.words} />
        {s.missing.length > 0 && <Missing words={s.missing} />}
        {s.missing_more.length > 0 && <details className="small"><summary>{s.missing_more.length} weitere Wörter, die du noch nicht hast</summary>
          <Missing words={s.missing_more} /></details>}
        {prep
          ? <>
              <p className="small">Dir fehlen noch wichtige Wörter. Besser kurz vorher üben, sie kommen dann in deine Wiederholung.</p>
              <a className="primary" href={learnHref("prep", s.id)} style={{ textAlign: "center" }}>📚 Erst Wörter üben · ca. 3 Min</a>
              <a className="secondary" href={learnHref("scenario", s.id)} style={{ textAlign: "center" }}>▶️ Trotzdem starten</a>
            </>
          : <a className="primary" href={learnHref("scenario", s.id)} style={{ textAlign: "center" }}>
              ▶️ {s.done && all ? "Nochmal spielen" : s.done ? `Weiter: ${s.units[unit]}` : `Einheit ${unit + 1}: ${s.units[unit]}`}</a>}
        <button className="secondary" onClick={close}>Schließen</button>
      </div>
    </div>
  );
}
