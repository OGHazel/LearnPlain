"use client";
// Fortschritt: was du kannst, Spickzettel, Gedächtnis, Baustellen mit Reparatur, Zahlen, Tempo und Zeitraffer.
import { useHome } from "@/controllers/useHome";
import { stage, type Merk } from "@/models";
import TabBar from "@/views/layout/TabBar";
import VersionInfo from "@/views/layout/VersionInfo";
import { Failed, Loading } from "@/views/layout/Status";

function MerkBox({ m }: { m: Merk }) {
  if (!m) return null;
  if (typeof m === "string") return <div className="small">{m}</div>;
  return <div className="small">{m.f && <div>📐 {m.f}</div>}{m.b && <div className="muted">💡 {m.b}</div>}</div>;
}

export default function HomeView() {
  const h = useHome();
  const v = h.view;
  return (
    <>
    <main>
      <h1>📈 Dein Fortschritt</h1>
      {h.error ? <Failed message={h.error} retry={h.reload} /> : !v ? <Loading /> : <>
        <h2 className="sec">✅ Das kannst du</h2>
        <div className="card can">
          {v.can.length ? v.can.map(c => <div key={c.text}>{c.emoji || "✅"} {c.text}
            {c.placed && <span className="muted small"> (eingestuft)</span>}</div>)
            : <div className="muted">Nach deiner ersten Lektion steht hier dein erster Kann-Satz.</div>}
        </div>

        {v.cheat.length > 0 && <>
          <h2 className="sec">🧠 Spickzettel</h2>
          <div className="card">{v.cheat.map(c => (
            <details key={c.id} className="cheat"><summary><b>{c.emoji} {c.title}</b>
              <span className="muted small"> · {c.interval === null ? "noch nicht gepflanzt" : `${stage(c.interval).e} ${stage(c.interval).n}`}{c.due && " · 💧 heute dran"}</span></summary>
              <MerkBox m={c.merk} />
              <div className="cheat-do"><a className="linkbtn" href={`/lernen?art=rule&lektion=${c.id}`}>💧 Üben · 5 Min</a>
                <a className="linkbtn" href={`/lernen?art=relearn&lektion=${c.id}`}>🔁 Nochmal lernen</a></div>
            </details>))}
            <div className="muted small">Jede Regel wächst vom Setzling 🌱 zum Baum 🌲, je länger du sie sicher kannst. Ihre schwächste Karte bestimmt die Größe.</div>
          </div>
        </>}

        <h2 className="sec">🧠 Gedächtnis ({v.memory.total} Karten)</h2>
        <div className="mem">
          <div><span aria-hidden>🌱</span><b>{v.memory.neu}</b>neu</div>
          <div><span aria-hidden>🌿</span><b>{v.memory.waechst}</b>wächst</div>
          <div><span aria-hidden>🌳</span><b>{v.memory.sitzt}</b>sitzt</div>
          <div><span aria-hidden>🌲</span><b>{v.memory.fest}</b>fest</div>
        </div>
        <p className="muted small">Jede richtige Wiederholung lässt eine Karte wachsen, ein Fehler setzt sie zurück, nie ganz auf null.</p>

        <h2 className="sec">🚧 Baustellen (letzte 14 Tage)</h2>
        <div className="card">
          {v.sites.length ? v.sites.map(s => (
            <div key={s.code} className="row site">
              <div className="grow">{s.label} <span className="muted small">· {s.count}×</span></div>
              {s.repairable ? <a className="linkbtn" href={`/lernen?art=repair&code=${s.code}`}>Reparieren · 5 Min</a>
                : <span className="muted small">noch zu wenig Übungsstoff · verschwindet nach 14 Tagen ohne neue Fehler</span>}
            </div>)) : <div className="muted">Keine Baustellen. 👷 Alles im grünen Bereich.</div>}
          {v.sites_done.map(s => <div key={s.code} className="site muted">✅ {s.label} <span className="small">· repariert</span></div>)}
          {v.sites.length > 0 && <div className="muted small">Ab 80 % richtig ist eine Baustelle abgehakt. Neue Fehler können sie wieder öffnen.</div>}
        </div>

        {v.sound_sites.length > 0 && <>
          <h2 className="sec">🗣️ Laut-Baustellen</h2>
          <div className="card">{v.sound_sites.map(x => (
            <div key={x.id} className="site"><b>{x.e} {x.t}</b> <span className="muted small">· {x.rate} % von {x.n}</span>
              <div className="small">{x.tip}</div></div>))}
            <div className="muted small">Kommt beim Nachsprechen und im Minimalpaar-Duell öfter dran.</div>
          </div>
        </>}

        <h2 className="sec">📊 Zahlen</h2>
        <div className="stat-row">
          <div className="stat"><b>{v.numbers.days}</b>Lerntage</div>
          <div className="stat"><b>{v.numbers.rate === null ? "–" : `${v.numbers.rate} %`}</b>Trefferquote</div>
          <div className="stat"><b>{v.numbers.speed ?? "–"}</b>⚡ pro Min.</div>
        </div>
        {h.canSpeed && <a className="secondary" href="/tempo" style={{ display: "block", textAlign: "center" }}>⚡ Tempo-Runde · 45 s</a>}
        <a className="secondary" href="/zeitraffer" style={{ display: "block", textAlign: "center" }}>📽️ So läuft dein Plan · 3 Wochen im Zeitraffer</a>
        <a className="secondary" href="/einstufung" style={{ display: "block", textAlign: "center" }}>📝 Einstufung wiederholen</a>

        <h2 className="sec">🗺️ Wörter je Cluster</h2>
        <p className="muted">{h.progress ? `${h.progress.due} Wiederholungen fällig` : "…"}</p>
        {h.levels.map(lv => (
          <section key={lv}>
            <h3>{lv}</h3>
            {h.clusters.filter(c => c.level === lv).map(c => {
              const p = h.progressOf(c.id); const pct = p ? Math.round((100 * p.seen) / Math.max(1, p.words)) : 0;
              return (
                <a key={c.id} href={`/cluster/${c.id}`} className="card" style={{ display: "block" }}>
                  <div className="row"><b className="grow">{c.title}</b><span className="muted small">{c.id}</span></div>
                  <div className="row" style={{ marginTop: 8 }}><div className="bar grow"><i style={{ width: `${pct}%` }} /></div><span className="small muted">{p?.seen ?? 0}/{c.word_count}</span></div>
                </a>
              );
            })}
          </section>
        ))}
      </>}
      <VersionInfo />
    </main>
    <TabBar active="/fortschritt" />
    </>
  );
}
