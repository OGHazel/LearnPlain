"use client";
// Entdecken: Wörter nach Niveau, Thema und Wortart stöbern und ins Heft nehmen.
import { MAX_PICK, useDiscover } from "@/controllers/useDiscover";
import { WT_NAMES } from "@/models";
import { Art } from "@/views/layout/Rich";
import { Failed, Loading } from "@/views/layout/Status";
import TabBar from "@/views/layout/TabBar";
import VocabTabs from "./VocabTabs";

export default function DiscoverView() {
  const d = useDiscover();
  const f = d.filters, n = d.picked.length, one = n === 1;
  return (
    <>
      <main className={n ? "with-pickbar" : ""}>
        <h1>Wörter</h1>
        <VocabTabs active="/woerter/entdecken" />
        <input type="search" placeholder="Suchen – Spanisch oder Deutsch" aria-label="Wörter suchen" maxLength={60}
          value={f.q} onChange={e => d.set({ q: e.target.value })} />
        <div className="seg" style={{ marginTop: 10 }} role="group" aria-label="Niveau">
          {["", ...d.levels].map(l => <button key={l} className={f.level === l ? "on" : ""} aria-pressed={f.level === l} onClick={() => d.set({ level: l })}>{l || "Alle"}</button>)}
        </div>
        <div className="filters">
          <select aria-label="Thema" value={f.cluster} onChange={e => d.set({ cluster: e.target.value })}>
            <option value="">Alle Themen</option>
            {d.topics.map(c => <option key={c.id} value={c.id}>{c.level} · {c.title}</option>)}
          </select>
          <select aria-label="Wortart" value={f.wt} onChange={e => d.set({ wt: e.target.value })}>
            <option value="">Alle Wortarten</option>
            {Object.entries(WT_NAMES).map(([k, name]) => <option key={k} value={k}>{name}</option>)}
          </select>
          <label className="check"><input type="checkbox" checked={f.fresh} onChange={e => d.set({ fresh: e.target.checked })} /> Nur neue</label>
        </div>
        {d.error && <Failed message={d.error} retry={d.retry} />}
        {!d.items ? !d.error && <Loading /> : !d.items.length
          ? !d.error && <p className="muted">Nichts gefunden. {f.fresh ? "Vielleicht steht es schon in deinem Heft: „Nur neue“ ausschalten zeigt alles." : "Probier es mit weniger Filtern."}</p>
          : <div className="card">
            {d.items.map(w => {
              const known = !!(w.recognize || w.produce);
              return <div key={w.id} className="vocab-row">
                <label className="grow pick">
                  <input type="checkbox" disabled={known} checked={known || d.picked.includes(w.id)} onChange={() => d.toggle(w.id)} />
                  <span aria-hidden style={{ fontSize: 22 }}>{w.emoji}</span>
                  <span><b lang="es"><Art es={w.es} /></b> <span className="muted small">{w.de.join(", ")}{known && " · im Heft"}</span></span>
                </label>
                <button className="tool" aria-label={`${w.es} anhören`} onClick={() => d.speak(w.es)}>🔊</button>
              </div>;
            })}
            <div className="muted small" style={{ marginTop: 6 }}>{d.items.length} von {d.total} Wörtern</div>
            {!d.loading && d.items.length < d.total && <button className="secondary" onClick={d.more}>Mehr laden</button>}
          </div>}
      </main>
      {n > 0 && <div className="pickbar" role="region" aria-label="Auswahl">
        <div className="row"><b className="grow">{n} ausgewählt</b><button className="linkbtn small" onClick={d.clear}>leeren</button></div>
        <div className="small muted">{n} {one ? "neues Wort kostet" : "neue Wörter kosten"} anfangs rund {n} {one ? "Wiederholung" : "Wiederholungen"} am Tag, später immer weniger.</div>
        {d.full && <div className="small" role="status">Mehr als {MAX_PICK} auf einmal bleibt eh nicht hängen. Nimm erst diese.</div>}
        {d.saveError && <div className="error" role="alert">{d.saveError}</div>}
        <div className="row">
          <button className="secondary grow" disabled={d.busy} onClick={() => d.save(false)}>🌱 Merken</button>
          <button className="primary grow" disabled={d.busy} onClick={() => d.save(true)}>▶️ Jetzt lernen</button>
        </div>
      </div>}
      {d.note && <div className="pickbar row" role="status"><span className="grow">{d.note}</span>
        <button className="tool" aria-label="Meldung schließen" onClick={d.hideNote}>✕</button></div>}
      <TabBar active="/woerter" />
    </>
  );
}
