// Kleine Leiste: wie viele Karten in welcher Wachstumsstufe stehen; leere Stufen bleiben weg.
import { STAGES } from "@/models";

export default function Stages({ stages }: { stages: number[] }) {
  return <span className="small stages">{STAGES.map((s, k) => stages[k] > 0 &&
    <span key={s.n} title={s.n}><span aria-hidden>{s.e}</span><span className="sr-only">{s.n}: </span>{stages[k]}</span>)}</span>;
}
