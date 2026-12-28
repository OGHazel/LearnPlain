"use client";
// Auswahl: Grammatik (choice, mit „Warum?“), Wort erkennen (vmc), Frage beim Beobachten, Stapelkarte (pick).
import { useMarks } from "@/controllers/learn/taskState";
import EsText from "@/views/layout/EsText";
import { FeedbackBox, type TaskProps } from "./parts";

export default function ChoiceTask(p: TaskProps & { kind: string }) {
  const m = useMarks(); const r = useMarks();
  const it = p.item;
  const resumed = it.phase === "r";   // nach Neuladen: Form war schon richtig, die Begründung ist dran
  const askReason = resumed || !!p.last?.feedback.ask_reason || (r.wrong.length > 0 && !p.last?.done);
  const locked = !!p.last?.done;
  async function pick(k: number, phase: "o" | "r") {
    if (p.busy || locked) return;
    const res = await p.send({ [phase]: k });
    if (!res) return;
    const mk = phase === "o" ? m : r;
    if (res.ok) mk.markRight(k); else mk.markWrong(k);
  }
  return (
    <div>
      {p.kind === "vmc"
        ? <div className="flip"><div className="es">{it.emoji} <EsText text={it.es} speak={p.speak} tap={locked} /></div><div className="muted">Was heißt das?</div></div>
        : p.kind === "pick" ? <div className="prompt">{it.q}</div>
        : <><div className="prompt"><EsText text={it.s} speak={p.speak} tap={locked || it.s.includes("___")} /></div>{it.q && <div className="question">{it.q}</div>}</>}
      {it.o.map((o: string, k: number) => <button key={k} disabled={locked || resumed || m.right !== null || m.wrong.includes(k)}
        className={`btn ${m.right === k ? "correct" : m.wrong.includes(k) ? "wrong" : ""}`} onClick={() => pick(k, "o")}>{o}</button>)}
      {askReason && it.r && <>
        <div className="question">Warum?</div>
        {it.r.map((o: string, k: number) => <button key={k} disabled={locked || r.wrong.includes(k)}
          className={`btn ${r.right === k ? "correct" : r.wrong.includes(k) ? "wrong" : ""}`} onClick={() => pick(k, "r")}>{o}</button>)}
      </>}
      <FeedbackBox last={p.last} cont={p.cont} />
    </div>
  );
}
