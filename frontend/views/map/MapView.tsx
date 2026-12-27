"use client";
// Weg: Stationen = Cluster mit ihren Lektionen und Szenarien; freies Üben mit den Spielen.
import { useLessonMap } from "@/controllers/useLessonMap";
import { useScenarios } from "@/controllers/useScenarios";
import TabBar from "@/views/layout/TabBar";
import { Failed, Loading } from "@/views/layout/Status";
import ScenarioSheet from "./ScenarioSheet";

const MARK = { learned: "✅", skipped: "⏭️", next: "▶️", open: "◽" } as const;

export default function MapView() {
  const m = useLessonMap();
  const sc = useScenarios();
  return (
    <>
      <main>
        <h1>Dein Weg</h1>
        {m.error ? <Failed message={m.error} retry={m.reload} /> : !m.clusters ? <Loading /> : m.levels.map(lv => (
          <section key={lv}>
            <h2 className="sec">{lv}</h2>
            {m.clusters!.filter(c => c.level === lv).map(c => {
              const ls = m.lessonsOf(c.id);
              return (
                <div key={c.id} className={`station ${m.isCurrent(c.id) ? "current" : ""} ${ls.length && !m.isReached(c.id) ? "locked" : ""}`}>
                  <div className="em" aria-hidden>{ls[0]?.emoji || "📍"}</div>
                  <div className="info">
                    <div className="nm">{c.title}</div>
                    {ls.length > 0 && <div className="lessons small">{ls.map(l => <div key={l.id}>{MARK[l.status]} {l.title}
                      {l.status === "next" && <b> – als Nächstes</b>}
                      {(l.status === "next" || l.status === "open") &&
                        <a className="linkbtn" href={`/lernen?art=pick&lektion=${l.id}`}> · Jetzt lernen</a>}</div>)}</div>}
                    {ls.length === 0 && <div className="muted small">Lektionen folgen</div>}
                    <div className="scenarios">
                      {sc.ofCluster(c.id).map(s => (
                        <button key={s.id} className="scn" onClick={() => sc.show(s.id)}>
                          <span aria-hidden>{s.emoji}</span> {s.title}
                          <span className="muted small"> · {s.done ? "✅ geschafft" : s.unit > 0 ? `${s.unit}/${s.units.length}` : s.words.key_miss ? `${s.words.ok + s.words.prac} von ${s.words.total} Wörtern` : "bereit"}</span>
                        </button>))}
                    </div>
                    <a className="linkbtn small" href={`/cluster/${c.id}`}>Freies Üben →</a>
                  </div>
                </div>
              );
            })}
          </section>
        ))}
        {sc.error && <Failed message={sc.error} retry={sc.reload} />}
      </main>
      {sc.open && <ScenarioSheet s={sc.open} close={sc.close} />}
      <TabBar active="/weg" />
    </>
  );
}
