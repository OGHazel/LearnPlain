"use client";
import { useEffect, useState } from "react";
import { api, Cluster, Progress } from "@/lib/api";

export default function Home() {
  const [cl, setCl] = useState<Cluster[]>([]); const [pr, setPr] = useState<Progress | null>(null);
  useEffect(() => { api<Cluster[]>("/content/clusters").then(setCl); api<Progress>("/progress/summary").then(setPr); }, []);
  const levels = Array.from(new Set(cl.map(c => c.level)));
  const p = (id: string) => pr?.clusters.find(x => x.id === id);
  return (
    <main>
      <h1>¡Hola!</h1>
      <p className="muted">{pr ? `${pr.due} Wiederholungen fällig` : "…"}</p>
      {levels.map(lv => (
        <section key={lv}>
          <h2>{lv}</h2>
          {cl.filter(c => c.level === lv).map(c => {
            const x = p(c.id); const pct = x ? Math.round((100 * x.seen) / Math.max(1, x.words)) : 0;
            return (
              <a key={c.id} href={`/cluster/${c.id}`} className="card" style={{ display: "block" }}>
                <div className="row"><b className="grow">{c.title}</b><span className="muted small">{c.id}</span></div>
                <div className="muted small">{c.scenarios.map(s => s.title).join(" · ")}</div>
                <div className="row" style={{ marginTop: 8 }}><div className="bar grow"><i style={{ width: `${pct}%` }} /></div><span className="small muted">{x?.seen ?? 0}/{c.word_count}</span></div>
              </a>
            );
          })}
        </section>
      ))}
    </main>
  );
}
