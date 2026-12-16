"use client";
// Schreiben: freier Text mit Live-Checkliste, danach Musterlösung und Selbstkorrektur nach Fehlerarten.
import { liveChecks, useWriteDraft } from "@/controllers/learn/taskState";
import { AccentBar, codeName, FeedbackBox, type TaskProps } from "./parts";

export default function WriteTask(p: TaskProps) {
  const it = p.item;
  const d = useWriteDraft();
  const checks = p.last?.feedback.checks ?? liveChecks({ minSent: it.minSent, req: it.req }, d.value);
  const reviewing = !!p.last?.feedback.checks && !p.last.done;
  return (
    <div>
      <div className="prompt" style={{ fontSize: 18 }}>{it.prompt}</div>
      <textarea ref={d.ref} lang="es" aria-label="Dein Text" value={d.value} disabled={!!p.last} onChange={e => d.setValue(e.target.value)} />
      {!p.last && <AccentBar insert={d.insert} />}
      <div className="check card" style={{ marginTop: 10 }}>
        {checks.map((c, k) => <div key={k}>{c.ok ? "✅" : "⬜"} {c.label}</div>)}
      </div>
      {!p.last && <button className="primary" disabled={d.value.trim().length < 5 || p.busy} onClick={() => p.send({ text: d.value })}>Abgeben</button>}
      {reviewing && <>
        <div className="card"><b>Musterlösung:</b><div lang="es" style={{ marginTop: 6 }}>{p.last!.feedback.model}</div></div>
        <p>Vergleiche mit deinem Text. Welche Fehler hast du gemacht? (antippen, auch keiner ist möglich)</p>
        <div className="chips">{(p.last!.feedback.codes ?? []).map(c => <button key={c} className={`chip ${d.codes.includes(c) ? "on" : ""}`}
          aria-pressed={d.codes.includes(c)} onClick={() => d.toggle(c)}>{codeName(c)}</button>)}</div>
        <button className="primary" disabled={p.busy} onClick={() => p.send({ self: d.codes })}>Fertig</button>
      </>}
      {p.last?.done && <FeedbackBox last={p.last} cont={p.cont} />}
    </div>
  );
}
