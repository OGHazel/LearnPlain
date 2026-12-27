"use client";
// Wortgarten: Wie viele Wörter heute wirklich dran wären, wie weit sie gewachsen sind und warum mehr Wörter
// mehr Pflege brauchen. Die Tagessitzung bleibt kurz, geübt wird hier in Runden.
import { words, type Garden } from "@/models";

const STAGES = [
  { e: "🌱", n: "Setzling", every: "fast täglich" },
  { e: "🌿", n: "Jungpflanze", every: "alle paar Tage" },
  { e: "🌳", n: "Jungbaum", every: "alle 1 bis 3 Wochen" },
  { e: "🌲", n: "Großer Baum", every: "ab 3 Wochen" },
];

export default function GardenCard({ g }: { g: Garden }) {
  if (!g.total) return null;
  return (
    <section className="card" aria-labelledby="garden-title">
      <h2 id="garden-title" className="garden-title">Dein Wortgarten</h2>
      <div className="garden">
        {STAGES.map((s, k) => <div key={s.n}><span aria-hidden>{s.e}</span><b>{g.stages[k]}</b>
          <span className="small">{s.n}</span><span className="muted small">{s.every}</span></div>)}
      </div>
      {g.due > 0 ? <>
        <p>Heute zum Wiederholen empfohlen: <b>{words(g.due)}</b></p>
        <a className="primary" style={{ textAlign: "center" }} href="/lernen?art=words">💧 {words(Math.min(g.due, g.round))} üben</a>
      </> : <p>💧 Alles gegossen – heute ist kein Wort mehr dran.</p>}
      <p className="muted small">Mehr Wörter heißt auch mehr Wiederholungen: Setzlinge brauchen fast täglich Wasser, große Bäume kaum
        noch. Dein Garten braucht zurzeit rund {g.per_day} {g.per_day === 1 ? "Wiederholung" : "Wiederholungen"} am Tag. Die
        Tagessitzung nimmt davon höchstens {g.daily} Wörter mit, den Rest übst du hier.</p>
    </section>
  );
}
