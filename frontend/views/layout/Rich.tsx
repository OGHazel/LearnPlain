// Text mit **fett** und *kursiv* als Inline-Teile (kommt so aus dem Backend, nie als HTML).
import type { Inline, TheoryBlock } from "@/models";

export function Rich({ c }: { c: Inline }) {
  return <>{c.map(([s, t], k) => s === "b" ? <b key={k}>{t}</b> : s === "i" ? <i key={k}>{t}</i> : <span key={k}>{t}</span>)}</>;
}

export function Blocks({ blocks }: { blocks: TheoryBlock[] }) {
  return (
    <div className="theory">
      {blocks.map((b, k) => b.t === "table"
        ? <table key={k}><thead><tr>{b.head.map((h, j) => <th key={j}><Rich c={h} /></th>)}</tr></thead>
            <tbody>{b.rows.map((r, j) => <tr key={j}>{r.map((c, i) => <td key={i}><Rich c={c} /></td>)}</tr>)}</tbody></table>
        : <div key={k} className={b.t === "note" ? "contrast" : undefined}><p><Rich c={b.c} /></p></div>)}
    </div>
  );
}

/** Spanische Artikel farbig: el blau, la rot (wie im Prototyp). */
export function Art({ es }: { es: string }) {
  const m = es.match(/^(el|la|los|las)\s(.+)$/);
  if (!m) return <>{es}</>;
  return <><span className={m[1].startsWith("e") || m[1] === "los" ? "art-m" : "art-f"}>{m[1]}</span> {m[2]}</>;
}
