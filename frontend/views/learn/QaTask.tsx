"use client";
// Stapelkarte „Frage und Antwort“: Die Antwort kommt erst nach dem Aufdecken vom Server, dann schätzt man sich selbst ein.
import type { TaskProps } from "./parts";

export default function QaTask(p: TaskProps) {
  const shown = p.last?.feedback.exact ? p.last.feedback : p.item.exact ? p.item : null;
  async function rate(knew: boolean) {
    const r = await p.send({ knew });
    if (r?.done && !r.finished) p.cont();   // Erklärung stand schon da, also gleich weiter
  }
  return (
    <div>
      <div className="prompt">{p.item.q}</div>
      {!shown ? <button className="primary" autoFocus disabled={p.busy} onClick={() => p.send({ show: true })}>Antwort zeigen</button> : <>
        <div className="card" role="status"><b className="card-answer">{shown.exact}</b>
          {shown.why && <div>{shown.why}</div>}<div className="muted small">{shown.note}</div></div>
        <div className="row">
          <button className="secondary grow" disabled={p.busy || !!p.last?.done} onClick={() => rate(false)}>✗ Wusste ich nicht</button>
          <button className="primary grow" style={{ marginTop: 10 }} disabled={p.busy || !!p.last?.done} onClick={() => rate(true)}>✓ Wusste ich</button></div>
      </>}
    </div>
  );
}
