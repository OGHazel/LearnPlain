"use client";
// Sitzungs-Player: Kapitel oben, eine Aufgabe nach der anderen, am Ende das Ergebnis.
import type { ComponentType } from "react";
import { useLearnSession } from "@/controllers/useLearnSession";
import { CHAPTERS, ERROR_CODES } from "@/models";
import { Failed, Loading } from "@/views/layout/Status";
import ChoiceTask from "./ChoiceTask";
import OrderTask from "./OrderTask";
import type { TaskProps } from "./parts";
import { FlipTask, IntroTask, NoticeTask, ReadTask, TheoryTask } from "./SimpleTasks";
import TextTask from "./TextTask";
import WriteTask from "./WriteTask";

const LABELS: Record<string, string> = {
  theory: "Erklärung", notice: "Beobachten", choice: "Auswahl", type: "Eintippen", order: "Satzbau", read: "Lesen",
  write: "Schreiben", review: "Wiederholung", vintro: "Neue Wörter", vmc: "Wort erkennen", vflip: "Wort erkennen",
  vtype: "Wort sagen", vsyn: "Synonym",
};
const VIEWS: Record<string, ComponentType<TaskProps & { kind: string }>> = {
  theory: TheoryTask, notice: NoticeTask, choice: ChoiceTask, vmc: ChoiceTask, type: TextTask, review: TextTask,
  vtype: TextTask, vsyn: TextTask, order: OrderTask, read: ReadTask, write: WriteTask, vintro: IntroTask, vflip: FlipTask,
};

export default function LearnView() {
  const s = useLearnSession();
  if (s.error && !s.session) return <main><Failed message={s.error} retry={s.reload} /></main>;
  if (!s.session) return <main><Loading /></main>;
  if (s.result) {
    const r = s.result;
    return (
      <main>
        <div className="done-hero" aria-hidden>{r.check ? (r.check.passed ? "🏆" : "💪") : "🎉"}</div>
        <h1 className="center">{r.check ? (r.check.passed ? "Nachprüfung bestanden!" : "Fast – nächste Woche nochmal") : "¡Hecho!"}</h1>
        <div className="stat-row">
          <div className="stat"><b>{r.pct} %</b>richtig</div>
          <div className="stat"><b>{r.new_cards}</b>neue Karten</div>
          <div className="stat"><b>{r.due_tomorrow}</b>morgen fällig</div>
        </div>
        {r.can && <div className="card" style={{ marginTop: 12 }}>✅ <b>Neu freigeschaltet:</b> {r.can}</div>}
        {r.check && <p className="muted">Ziel waren {r.check.goal} %, du hattest {r.check.pct} %.</p>}
        {r.top_error && <div className="card">🔧 Häufigster Fehler heute: <b>{r.top_error.code} · {ERROR_CODES[r.top_error.code] ?? r.top_error.label}</b> ({r.top_error.count}×)</div>}
        {r.consolidate && <p>Morgen festigen wir diese Lektion noch einmal, bevor Neues kommt.</p>}
        <a className="primary" href="/" style={{ textAlign: "center" }}>Fertig</a>
      </main>
    );
  }
  const { session, task } = s;
  if (!task) return <main><Loading /></main>;
  const View = VIEWS[task.type];
  const nowCh = task.ch;
  const idx = session.chapters.indexOf(nowCh);
  return (
    <main>
      <div className="topbar">
        <a className="x" href="/" aria-label="Pause – später weitermachen">✕</a>
        <div className="dots">{session.chapters.map((c, k) => <span key={c} className={`dot ${c === nowCh ? "now" : k < idx ? "past" : ""}`}>
          {CHAPTERS[c].e}{c === nowCh ? ` ${CHAPTERS[c].n}` : ""}</span>)}</div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={session.pos} aria-valuemax={session.tasks.length}>
        <div style={{ width: `${(100 * session.pos) / session.tasks.length}%` }} /></div>
      <div className="task-label">{CHAPTERS[nowCh].n.toUpperCase()} · {LABELS[task.type] ?? task.type}{task.test ? " · ohne Hilfen" : ""}{task.again ? " · nochmal" : ""}</div>
      {task.info && <div className="fb hint" style={{ marginTop: 0, marginBottom: 10 }}>{task.info}</div>}
      {s.error && <div className="error" role="alert">{s.error}</div>}
      {View ? <View key={`${session.pos}/${session.tasks.length}`} kind={task.type} item={task.item} test={task.test}
        last={s.last} busy={s.busy} send={s.send} cont={s.cont} speak={s.speak} />
        : <p>Unbekannter Aufgabentyp {task.type}</p>}
    </main>
  );
}
