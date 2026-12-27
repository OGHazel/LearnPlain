"use client";
// Spanischer Text mit antippbaren Wörtern (Aufgabe 13): Antippen zeigt Grundform und Bedeutung und spricht
// das Wort. tap={false}, solange die Übersetzung die Lösung verraten würde.
import { useWordPopup } from "@/controllers/useLookup";

const SPLIT = /([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)/;

type Props = { text: string; speak: (t: string, url?: string | null) => void; tap?: boolean };

export default function EsText({ text, speak, tap = true }: Props) {
  const w = useWordPopup();
  if (!tap) return <span lang="es">{text}</span>;
  const parts = text.split(SPLIT);
  async function pick(k: number, word: string) {
    const d = await w.show(k, word);
    if (d) speak(d.form, d.audio);
  }
  return (
    <span lang="es">
      {parts.map((part, k) => k % 2 === 0 ? <span key={k}>{part}</span> : (
        <span key={k} className="tapw-wrap">
          <button type="button" className={`tapw ${w.open === k ? "on" : ""}`} onClick={() => pick(k, part)}>{part}</button>
          {w.open === k && (
            <span className="tapw-pop" role="dialog" aria-label={`Übersetzung von ${part}`}>
              <button type="button" className="tapw-x" aria-label="Schließen" onClick={w.close}>✕</button>
              {w.error ? <span className="muted">{w.error}</span>
                : !w.data ? <span className="muted">…</span>
                : w.data.entries.length === 0 ? <span className="muted">Keine Übersetzung gefunden</span>
                : w.data.entries.map(e => <span key={e.es} className="tapw-entry"><b>{e.es}</b><span>{e.de.join(", ")}</span></span>)}
              {w.noted && <span className="tapw-noted small">🌱 {w.noted} ist jetzt im Vokabelheft</span>}
            </span>)}
        </span>))}
    </span>
  );
}
