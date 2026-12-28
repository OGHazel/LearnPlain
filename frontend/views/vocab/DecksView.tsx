"use client";
// Lernstapel aus Inhaltspaketen, getrennt vom Spanischkurs gezählt.
import { deckHref, useDecks } from "@/controllers/useFree";
import type { DeckInfo } from "@/models";
import { Failed, Loading } from "@/views/layout/Status";
import TabBar from "@/views/layout/TabBar";
import Stages from "./Stages";
import VocabTabs from "./VocabTabs";

const HELP = "https://github.com/OGHazel/LearnPlain/blob/main/packages/README.md";

function Deck({ d }: { d: DeckInfo }) {
  const open = d.due + d.new > 0;
  const body = <>
    <div className="row"><b className="grow">{d.title}</b><Stages stages={d.stages} /></div>
    <div className="small">{open ? `${d.due} fällig · ${d.new} neu` : "💧 Alles gegossen"} · {d.total} {d.total === 1 ? "Karte" : "Karten"}</div>
    <div className="muted small">{d.authors.join(", ")} · {d.license}</div>
  </>;
  return open ? <a className="card scn-next" href={deckHref(d.id)}>{body}</a> : <div className="card">{body}</div>;
}

export default function DecksView() {
  const { data, error, reload } = useDecks();
  return (
    <>
      <main>
        <h1>Wörter</h1>
        <VocabTabs active="/woerter/stapel" />
        {error ? <Failed message={error} retry={reload} /> : !data ? <Loading /> : <>
          {data.problems.length > 0 && <div className="error" role="alert"><b>Beim letzten Import übersprungen</b>
            <ul>{data.problems.map(p => <li key={p}>{p}</li>)}</ul></div>}
          {data.decks.map(d => <Deck key={d.id} d={d} />)}
          {!data.decks.length && <div className="card">
            <p><b>Noch keine Stapel.</b> Ein Stapel ist ein Ordner mit Karten zu einem beliebigen Thema, egal ob Anatomie oder Weinkunde.</p>
            <p>Kopiere <code>packages/_vorlage</code>, trag deine Karten ein und starte die App neu. <a href={HELP}>So geht’s</a></p>
          </div>}
        </>}
      </main>
      <TabBar active="/woerter" />
    </>
  );
}
