"use client";
import type { ComponentType } from "react";
import type { GameProps } from "@/controllers/games/types";
import { usePlay } from "@/controllers/usePlay";
import { TIER_NAMES } from "@/models";
import ArtikelSwipeView from "@/views/games/ArtikelSwipeView";
import FfFalleView from "@/views/games/FfFalleView";
import SatzpuzzleView from "@/views/games/SatzpuzzleView";
import ResultView from "./ResultView";

// Welche View zu welchem Spiel gehört. Neues Spiel: hier eintragen (und PLAYABLE_GAMES im Backend).
const GAMES: Record<string, ComponentType<GameProps<any>>> = {
  artikel_swipe: ArtikelSwipeView, ff_falle: FfFalleView, satzpuzzle: SatzpuzzleView,
};

export default function PlayView({ slotId, tier }: { slotId: string; tier: number }) {
  const { round, result, wrongItems, finish, again } = usePlay(slotId, tier);
  if (!round) return <main className="muted">Lädt …</main>;
  const Game = GAMES[round.game];
  if (!round.implemented || !Game) return <main><h1>{round.name}</h1><p className="muted">Dieses Spiel ist noch nicht gebaut.</p></main>;
  if (round.items.length === 0) return <main><h1>{round.name}</h1><p className="muted">Für diese Stufe gibt es noch keine Inhalte.</p></main>;
  if (result) return <ResultView game={round.game} result={result} wrongItems={wrongItems} onAgain={again} />;
  return (
    <main>
      <div className="row"><b className="grow">{round.name}</b><span className="pill">{TIER_NAMES[round.tier]}</span></div>
      <Game items={round.items} params={round.params || {}} tier={round.tier} onDone={finish} />
    </main>
  );
}
