"use client";
// Weg: Stationen = Cluster mit ihren Lektionen; Szenarien noch gesperrt; freies Üben mit den Spielen.
import { useLessonMap } from "@/controllers/useLessonMap";
import TabBar from "@/views/layout/TabBar";
import { Failed, Loading } from "@/views/layout/Status";

const MARK = { learned: "✅", skipped: "⏭️", next: "▶️", open: "◽" } as const;

export default function MapView() {
  const m = useLessonMap();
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
                      {l.status === "next" && <b> – als Nächstes</b>}</div>)}</div>}
                    {ls.length === 0 && <div className="muted small">Lektionen folgen</div>}
                    <div className="muted small" style={{ marginTop: 4 }}>🔒 Szenarien: {c.scenarios.map(s => s.title).join(" · ")}</div>
                    <a className="linkbtn small" href={`/cluster/${c.id}`}>Freies Üben →</a>
                  </div>
                </div>
              );
            })}
          </section>
        ))}
      </main>
      <TabBar active="/weg" />
    </>
  );
}
