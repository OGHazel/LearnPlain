"use client";
import { use, useEffect, useState } from "react";
import { api, Cluster } from "@/lib/api";

const TIER = { 1: "Einstieg", 2: "Mix", 3: "Boss" } as Record<number, string>;

export default function ClusterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [c, setC] = useState<Cluster | null>(null);
  useEffect(() => { api<Cluster>(`/content/clusters/${id}`).then(setC); }, [id]);
  if (!c) return <main className="muted">Lädt …</main>;
  return (
    <main>
      <a href="/" className="muted small">← Übersicht</a>
      <h1>{c.title}</h1>
      <div className="muted small">{c.id} · {c.word_count} Wörter · {c.blocks.join(" · ")}</div>
      <h2>Szenarien</h2>
      <div className="row">{c.scenarios.map(s => <span key={s.n} className="pill">{s.title}</span>)}</div>
      <h2>Spiele</h2>
      {c.slots.map(s => (
        <div key={s.id} className="card" style={{ opacity: s.ready ? 1 : 0.55 }}>
          <div className="row"><b className="grow">{s.name}</b><span className="muted small">{s.focus}</span></div>
          {s.ready ? (
            <div className="row" style={{ marginTop: 10 }}>
              {s.tiers.map(t => <a key={t} className={`btn ${t === s.tiers[0] ? "primary" : ""}`} href={`/play/${s.id}?tier=${t}`}>{TIER[t]}</a>)}
            </div>
          ) : <div className="muted small" style={{ marginTop: 6 }}>Kommt später (Inhalte entstehen mit der Story bzw. Spiel noch nicht gebaut)</div>}
        </div>
      ))}
    </main>
  );
}
