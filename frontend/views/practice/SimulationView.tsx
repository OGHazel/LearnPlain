"use client";
// Zeitraffer: der echte Planer auf einer Kopie deines Stands. Ein simulierter Lerner antwortet meistens richtig.
import { useSimulation } from "@/controllers/useSimulation";
import { Failed, Loading } from "@/views/layout/Status";

export default function SimulationView() {
  const z = useSimulation(21);
  const rows = z.sim?.days ?? [];
  const max = Math.max(1, ...rows.filter(r => !r.rest).map(r => (r.old ?? 0) + (r.neu ?? 0)));
  return (
    <main>
      <a className="linkbtn" href="/fortschritt">← zurück</a>
      <h1>📽️ Dein Plan im Zeitraffer</h1>
      <div className="card"><p>Das ist <b>der echte Planer der App</b>, angewendet auf eine Kopie deines Stands. Deine Daten
        bleiben unverändert. Jeder 7. Tag ist Pause, jeder Durchlauf fällt etwas anders aus.</p>
        <p className="small">🟦 Altes (Wiederholung) · 🟥 Neues</p></div>
      {z.error ? <Failed message={z.error} retry={z.reload} /> : !z.sim ? <Loading /> : <>
        {rows.map(r => r.rest
          ? <div key={r.day} className="card muted" style={{ padding: "8px 12px" }}>Tag {r.day} · 😴 Pause – nichts geht verloren</div>
          : <div key={r.day} className="card" style={{ padding: "10px 12px" }}>
              <div className="row"><b className="grow">Tag {r.day}</b><span className="muted small">🔁 {r.old} · 💡 {r.neu}</span></div>
              <div className="simbar" style={{ width: `${Math.max(18, (100 * ((r.old ?? 0) + (r.neu ?? 0))) / max)}%` }}>
                <div style={{ flex: r.old ?? 0, background: "#3b7dd8" }} /><div style={{ flex: r.neu ?? 0, background: "#c0392b" }} /></div>
              {(r.events ?? []).map(e => <div key={e} className="small">{e}</div>)}
            </div>)}
        <div className="card">Nach 3 Wochen: 🌱 {z.sim.memory.neu} · 🌿 {z.sim.memory.waechst} · 🌳 {z.sim.memory.sitzt} · 🌲 {z.sim.memory.fest}</div>
        <button className="secondary" onClick={z.reload}>🎲 Nochmal würfeln</button>
      </>}
    </main>
  );
}
