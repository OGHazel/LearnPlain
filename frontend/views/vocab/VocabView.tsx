"use client";
// Vokabelheft: eigene Wörter, Suche auch nach Formen, Filter nach Wortart, Gedächtnis je Fähigkeit.
import { memoryIcon, useVocab } from "@/controllers/useVocab";
import { WT_NAMES } from "@/models";
import { Art } from "@/views/layout/Rich";
import TabBar from "@/views/layout/TabBar";
import GardenCard from "@/views/vocab/GardenCard";
import VocabTabs from "@/views/vocab/VocabTabs";
import WordCard from "@/views/vocab/WordCard";
import { Failed, Loading } from "@/views/layout/Status";

const FILTERS = ["", "N", "V", "Adj", "Adv", "Chunk"];

export default function VocabView() {
  const v = useVocab();
  return (
    <>
      <main>
        <h1>Wörter</h1>
        <VocabTabs active="/woerter" />
        {v.gardenError && <Failed message={v.gardenError} retry={v.loadGarden} />}
        {v.garden && !v.q && <GardenCard g={v.garden} />}
        <input type="search" placeholder="Suchen – auch „tengo“ oder „mesas“" aria-label="Wörter suchen" lang="es"
          value={v.q} onChange={e => v.setQ(e.target.value)} />
        <div className="seg" style={{ marginTop: 10 }} role="group" aria-label="Wortart">
          {FILTERS.map(f => <button key={f} className={v.wt === f ? "on" : ""} aria-pressed={v.wt === f} onClick={() => v.setWt(f)}>{f ? WT_NAMES[f] : "Alle"}</button>)}
        </div>
        <p className="muted small">👁 erkennen · 🗣 selbst sagen · 🌱 neu → 🌿 → 🌳 → 🌲 sitzt · Wort antippen zeigt alle Formen</p>
        {v.cardError && <div className="error" role="alert">{v.cardError}</div>}
        {v.error ? <Failed message={v.error} retry={v.retry} /> : !v.items ? <Loading /> : v.items.length === 0
          ? <p className="muted">{v.q || v.wt ? "Nicht in deinem Vokabelheft – vielleicht kommt das Wort noch." : "Noch keine Wörter – starte deine erste Sitzung unter „Heute“ oder such dir unter „Entdecken“ welche aus."}</p>
          : <div className="card">{v.items.map(w => (
            <div key={w.id} className="vocab-row">
              <span aria-hidden style={{ fontSize: 22 }}>{w.emoji}</span>
              <button type="button" className="grow vocab-open" aria-label={`${w.es}: Wortkarte öffnen`} onClick={() => v.open(w.id)}>
                <b><Art es={w.es} /></b><span className="muted small">{w.de.join(", ")}</span></button>
              <span className="small" title="erkennen / sagen">👁{memoryIcon(w.recognize)} 🗣{memoryIcon(w.produce)}</span>
              <button className="tool" aria-label={`${w.es} anhören`} onClick={() => v.speak(w.es)}>🔊</button>
            </div>))}
            <div className="muted small" style={{ marginTop: 6 }}>{v.items.length} Wörter</div></div>}
      </main>
      {v.card && <WordCard w={v.card} speak={v.speak} close={v.close} />}
      <TabBar active="/woerter" />
    </>
  );
}
