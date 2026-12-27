"use client";
// Wortkarte: Bedeutung, Beispiel, Gedächtnisstand und alle Formen, nach Gruppen (Vergangenheit, Subjuntivo …).
import { useEffect, useState } from "react";
import { memoryIcon } from "@/controllers/useVocab";
import type { FormSection, WordDetail } from "@/models";
import { Art } from "@/views/layout/Rich";

type Props = { w: WordDetail; speak: (t: string, url?: string | null) => void; close: () => void };

function FormTable({ s }: { s: FormSection }) {
  return (
    <section className="forms">
      <h3>{s.title}{s.use && <span className="muted small"> · {s.use}</span>}</h3>
      <table><tbody>{s.rows.map(([who, form]) => (
        <tr key={who}><th scope="row">{who}</th><td lang="es">{form}</td></tr>))}</tbody></table>
    </section>
  );
}

export default function WordCard({ w, speak, close }: Props) {
  const groups = [...new Set(w.sections.map(s => s.group))];
  const [group, setGroup] = useState(groups[0] ?? "");
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [close]);
  return (
    <div className="sheet-bg" role="dialog" aria-modal="true" aria-labelledby="wc-title" onClick={close}>
      <div className="sheet tall" onClick={e => e.stopPropagation()}>
        <div className="wc-head">
          <span style={{ fontSize: 30 }} aria-hidden>{w.emoji}</span>
          <div className="grow"><h2 id="wc-title" lang="es"><Art es={w.es} /></h2><div>{w.de.join(", ")}</div></div>
          <button className="tool" aria-label={`${w.es} anhören`} onClick={() => speak(w.es, w.audio)}>🔊</button>
        </div>
        <p className="muted small">{w.recognize || w.produce
          ? <>👁{memoryIcon(w.recognize)} erkennen · 🗣{memoryIcon(w.produce)} selbst sagen</> : "Noch nicht in deinem Heft"}</p>
        {w.ex[0] && <p className="wc-ex"><span lang="es">{w.ex[0]}</span>{" "}
          <button className="tool" aria-label="Beispielsatz anhören" onClick={() => speak(w.ex[0])}>🔊</button><br />
          <span className="muted small">{w.ex[1]}</span></p>}
        {w.mn && <p className="small">💡 {w.mn}</p>}
        {w.ff && <p className="small">⚠️ {w.ff}</p>}
        {groups.length > 1 && <div className="seg" role="group" aria-label="Zeiten">
          {groups.map(g => <button key={g} className={g === group ? "on" : ""} aria-pressed={g === group} onClick={() => setGroup(g)}>{g}</button>)}
        </div>}
        <div className="forms-grid">{w.sections.filter(s => s.group === group).map(s => <FormTable key={s.title} s={s} />)}</div>
        {!w.sections.length && <p className="muted small">Dieses Wort ändert seine Form nicht.</p>}
        <button className="secondary" onClick={close}>Schließen</button>
      </div>
    </div>
  );
}
