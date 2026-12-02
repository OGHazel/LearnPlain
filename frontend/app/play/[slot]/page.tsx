"use client";
import { use, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import ArtikelSwipe from "@/components/games/ArtikelSwipe";
import FfFalle from "@/components/games/FfFalle";
import Satzpuzzle from "@/components/games/Satzpuzzle";

export type Result = { item_id: string; correct: boolean; answer?: string; ms?: number };
export type GameProps = { items: any[]; params: Record<string, any>; tier: number; onDone: (r: Result[]) => void };
type Round = { session_id: number | null; game: string; name: string; focus?: string; tier: number; implemented: boolean; params: any; items: any[] };

const GAMES: Record<string, (p: GameProps) => React.ReactNode> = { artikel_swipe: ArtikelSwipe, ff_falle: FfFalle, satzpuzzle: Satzpuzzle };

export default function Play({ params, searchParams }: { params: Promise<{ slot: string }>; searchParams: Promise<{ tier?: string }> }) {
  const { slot } = use(params); const { tier } = use(searchParams);
  const [round, setRound] = useState<Round | null>(null);
  const [res, setRes] = useState<any>(null);
  const [n, setN] = useState(0);
  const t0 = useRef(Date.now());

  useEffect(() => {
    setRes(null); setRound(null); t0.current = Date.now();
    api<Round>(`/games/slots/${slot}/round?tier=${tier || 1}`, { method: "POST" }).then(setRound);
  }, [slot, tier, n]);

  async function done(results: Result[]) {
    const r = await api(`/games/sessions/${round!.session_id}/finish`, { method: "POST", body: { attempts: results, duration_ms: Date.now() - t0.current } });
    setRes({ ...r, results });
  }

  if (!round) return <main className="muted">Lädt …</main>;
  if (!round.implemented || !GAMES[round.game]) return <main><h1>{round.name}</h1><p className="muted">Dieses Spiel ist noch nicht gebaut.</p></main>;
  if (round.items.length === 0) return <main><h1>{round.name}</h1><p className="muted">Für diese Stufe gibt es noch keine Inhalte.</p></main>;

  if (res) {
    const wrong = round.items.filter(it => res.wrong.includes(it.id));
    return (
      <main>
        <h1>{res.correct === res.total ? "¡Perfecto!" : res.correct / res.total >= 0.7 ? "¡Muy bien!" : "¡Sigue así!"}</h1>
        <div className="big">{res.correct} / {res.total}</div>
        <div className="muted">Bestwert auf dieser Stufe: {res.best}</div>
        {wrong.length > 0 && <><h2>Nochmal ansehen</h2>{wrong.map(it => (
          <div key={it.id} className="card small">{round.game === "artikel_swipe" ? `${it.article} ${it.word} – ${it.de}` : round.game === "ff_falle" ? `${it.es} = ${it.truth}. ${it.explain}` : <>{it.es}<div className="muted">{it.de}</div></>}</div>
        ))}</>}
        <div className="row" style={{ marginTop: 20 }}>
          <button className="primary" onClick={() => setN(n + 1)}>Nochmal</button>
          <button onClick={() => history.back()}>Zurück</button>
        </div>
      </main>
    );
  }
  const G = GAMES[round.game];
  return (
    <main>
      <div className="row"><b className="grow">{round.name}</b><span className="pill">{["", "Einstieg", "Mix", "Boss"][round.tier]}</span></div>
      <G items={round.items} params={round.params || {}} tier={round.tier} onDone={done} />
    </main>
  );
}
