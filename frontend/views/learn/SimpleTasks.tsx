"use client";
// Erklärung, neue Wörter, Umdrehen, Beobachten, Lesen.
import { useNotice, useReadQuiz, useReveal } from "@/controllers/learn/taskState";
import type { WordCard } from "@/models";
import EsText from "@/views/layout/EsText";
import { Art, Blocks } from "@/views/layout/Rich";
import ChoiceTask from "./ChoiceTask";
import { FeedbackBox, type TaskProps } from "./parts";

export function TheoryTask(p: TaskProps) {
  const it = p.item;
  return (
    <div>
      <h2>{it.title}</h2>
      <Blocks blocks={it.blocks} />
      {it.merk && <div className="card merk"><b>📌 Formel:</b> {it.merk.f}<br /><b>🧠 Eselsbrücke:</b> {it.merk.b}</div>}
      <button className="primary" autoFocus disabled={p.busy} onClick={() => p.send({})}>Verstanden</button>
    </div>
  );
}

export function IntroTask(p: TaskProps) {
  return (
    <div>
      <h2>Neue Wörter</h2>
      {(p.item.words as WordCard[]).map(w => (
        <div key={w.id} className="card">
          <div className="row"><span style={{ fontSize: 28 }} aria-hidden>{w.emoji}</span>
            <div className="grow"><b style={{ fontSize: 19 }}><Art es={w.es} /></b><div className="muted">{w.de.join(", ")}</div></div>
            <button className="tool" aria-label={`${w.es} anhören`} onClick={() => p.speak(w.es, w.audio)}>🔊</button></div>
          {w.ex?.[0] && <div className="small" style={{ marginTop: 6 }}><i><EsText text={w.ex[0]} speak={p.speak} /></i> <span className="muted">– {w.ex[1]}</span></div>}
          {w.mn && <div className="small muted">💡 {w.mn}</div>}
        </div>))}
      <button className="primary" disabled={p.busy} onClick={() => p.send({})}>Weiter</button>
    </div>
  );
}

export function FlipTask(p: TaskProps) {
  const r = useReveal();
  const it = p.item;
  return (
    <div>
      <div className="card flip">
        <div className="es">{it.emoji} {r.shown ? <EsText text={it.es} speak={p.speak} /> : <Art es={it.es} />}</div>
        <button className="tool" style={{ marginTop: 8 }} onClick={() => p.speak(it.es)}>🔊 anhören</button>
        {r.shown && <div className="de">{it.de.join(", ")}</div>}
      </div>
      {!r.shown ? <button className="primary" autoFocus onClick={r.show}>Bedeutung zeigen</button>
        : !p.last && <div className="row">
          <button className="secondary grow" disabled={p.busy} onClick={() => p.send({ knew: false })}>✗ Wusste ich nicht</button>
          <button className="primary grow" style={{ marginTop: 10 }} disabled={p.busy} onClick={() => p.send({ knew: true })}>✓ Wusste ich</button></div>}
      <FeedbackBox last={p.last} cont={p.cont} />
    </div>
  );
}

export function NoticeTask(p: TaskProps) {
  const it = p.item;
  const n = useNotice(it.text, it.targets);
  return (
    <div>
      <div className="task-label">Beobachten: Tippe alle Wörter an, die zur neuen Regel gehören ({n.found.length}/{n.total}).</div>
      <div className="textbox" lang="es">
        {n.words.map((w, k) => <button key={k} className={`w ${n.found.includes(k) ? "found" : n.miss === k ? "miss" : n.reveal && n.isTarget(w) ? "reveal" : ""}`}
          onClick={() => n.tap(k)}>{w}</button>)}
      </div>
      {!n.done ? <button className="linkbtn" style={{ marginTop: 8 }} onClick={n.showAll}>Alle zeigen</button>
        : <ChoiceTask {...p} kind="choice" item={{ s: "", q: it.q.q, o: it.q.o }} />}
    </div>
  );
}

export function ReadTask(p: TaskProps) {
  const it = p.item;
  const q = useReadQuiz();
  const cur = it.q[q.qi];
  async function pick(k: number) {
    if (p.busy || q.picked !== null) return;
    q.setPicked(k);
    const r = await p.send({ q: q.qi, o: k });
    if (r && !r.done) setTimeout(q.next, r.ok ? 700 : 1600);
  }
  const answer = p.last?.feedback.answer;
  return (
    <div>
      <h2>{it.title}</h2>
      <div className="textbox" lang="es">
        {String(it.text).split("\n").map((line: string, k: number) => <div key={k}>
          <button className="tool" aria-label="Zeile vorlesen" onClick={() => p.speak(line)}>▶</button>{" "}
          <EsText text={line} speak={p.speak} /></div>)}
      </div>
      {it.gloss && Object.keys(it.gloss).length > 0 && <details className="gloss">
        <summary>Wörter im Text</summary>
        <dl>{Object.entries(it.gloss as Record<string, string>).map(([es, de]) =>
          <div key={es}><dt lang="es">{es}</dt><dd>{de}</dd></div>)}</dl>
      </details>}
      {cur && <>
        <div className="question">{q.qi + 1}/{it.q.length}: <EsText text={cur.q} speak={p.speak} /></div>
        {cur.o.map((o: string, k: number) => <button key={k} disabled={q.picked !== null}
          className={`btn ${q.picked !== null && answer === k ? "correct" : q.picked === k && answer !== k ? "wrong" : ""}`}
          onClick={() => pick(k)}>{o}</button>)}
      </>}
      {p.last?.done && <FeedbackBox last={p.last} cont={p.cont} />}
    </div>
  );
}
