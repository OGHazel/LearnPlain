"use client";
import { useHome } from "@/controllers/useHome";
import TabBar from "@/views/layout/TabBar";

// Fortschritt je Cluster (Kann-Sätze, Baustellen und Gedächtnis-Stufen folgen mit PR C).
export default function HomeView() {
  const { clusters, progress, levels, progressOf } = useHome();
  return (
    <>
    <main>
      <h1>Fortschritt</h1>
      <p className="muted">{progress ? `${progress.due} Wiederholungen fällig` : "…"}</p>
      {levels.map(lv => (
        <section key={lv}>
          <h2>{lv}</h2>
          {clusters.filter(c => c.level === lv).map(c => {
            const p = progressOf(c.id); const pct = p ? Math.round((100 * p.seen) / Math.max(1, p.words)) : 0;
            return (
              <a key={c.id} href={`/cluster/${c.id}`} className="card" style={{ display: "block" }}>
                <div className="row"><b className="grow">{c.title}</b><span className="muted small">{c.id}</span></div>
                <div className="muted small">{c.scenarios.map(s => s.title).join(" · ")}</div>
                <div className="row" style={{ marginTop: 8 }}><div className="bar grow"><i style={{ width: `${pct}%` }} /></div><span className="small muted">{p?.seen ?? 0}/{c.word_count}</span></div>
              </a>
            );
          })}
        </section>
      ))}
    </main>
    <TabBar active="/fortschritt" />
    </>
  );
}
