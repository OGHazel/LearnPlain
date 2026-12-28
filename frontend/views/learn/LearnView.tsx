"use client";
// Sitzungs-Player: Kapitel oben, eine Aufgabe nach der anderen, am Ende das Ergebnis.
import type { ComponentType } from "react";
import { deckHref, formsHref } from "@/controllers/useFree";
import { homeOf, useLearnSession } from "@/controllers/useLearnSession";
import { learnHref } from "@/controllers/useScenarios";
import { CHAPTERS, ERROR_CODES, words } from "@/models";
import type { SessionKind } from "@/models";
import { Failed, Loading } from "@/views/layout/Status";
import ChoiceTask from "./ChoiceTask";
import OrderTask from "./OrderTask";
import type { TaskProps } from "./parts";
import { FlipTask, IntroTask, NoticeTask, ReadTask, TheoryTask } from "./SimpleTasks";
import QaTask from "./QaTask";
import RoleTask from "./RoleTask";
import SpeakTask, { DictTask } from "./SpeakTask";
import TextTask from "./TextTask";
import WriteTask from "./WriteTask";

const LABELS: Record<string, string> = {
  theory: "Erklärung", notice: "Beobachten", choice: "Auswahl", type: "Eintippen", order: "Satzbau", read: "Lesen",
  write: "Schreiben", review: "Wiederholung", vintro: "Neue Wörter", vmc: "Wort erkennen", vflip: "Wort erkennen",
  vtype: "Wort eintippen", vsyn: "Synonym", role: "Rollenspiel",
  parrot: "Nachsprechen", pair: "Minimalpaar", vsay: "Wort sagen", dict: "Diktat",
  form: "Verbform", qa: "Frage", cloze: "Lücke füllen", pick: "Auswahl",
};
const VIEWS: Record<string, ComponentType<TaskProps & { kind: string }>> = {
  theory: TheoryTask, notice: NoticeTask, choice: ChoiceTask, vmc: ChoiceTask, type: TextTask, review: TextTask,
  vtype: TextTask, vsyn: TextTask, order: OrderTask, read: ReadTask, write: WriteTask, vintro: IntroTask, vflip: FlipTask,
  role: RoleTask, parrot: SpeakTask, pair: SpeakTask, vsay: SpeakTask, dict: DictTask,
  form: TextTask, qa: QaTask, cloze: TextTask, pick: ChoiceTask,
};

type RepeatProps = { offer: ReturnType<typeof useLearnSession>["offer"]; decide: (yes: boolean) => void; note: string };

// „Lektion wiederholen?“ nach schwachem Nachschub; die Lektion bleibt bis dahin abgehakt
function RepeatSheet({ offer, decide, note }: RepeatProps) {
  if (note) return <div className="fb ok" role="status">🔁 {note}</div>;
  if (!offer) return null;
  return (
    <div className="sheet-bg" role="dialog" aria-modal="true" aria-labelledby="repeat-title">
      <div className="sheet">
        <div style={{ fontSize: 34 }} aria-hidden>🔁</div>
        <h2 id="repeat-title">Lektion wiederholen?</h2>
        <p>Beim Nachschub zu <b>„{offer.title}“</b> waren {offer.wrong} von {offer.total} Antworten falsch.
          Möchtest du die Lektion wiederholen? Sie kommt dann als nächste Tageslektion, auch wenn sie schon abgehakt ist.</p>
        <button className="primary" onClick={() => decide(true)}>Ja, wiederholen</button>
        <button className="secondary" onClick={() => decide(false)}>Nein, weiter wie geplant</button>
      </div>
    </div>
  );
}

const KINDS: SessionKind[] = ["daily", "scenario", "prep", "repair", "pick", "words", "rule", "relearn", "learn", "forms", "deck"];

export default function LearnView({ art = "daily", scenario = "", code = "", lektion = "", verben = "", stapel = "" }:
  { art?: string; scenario?: string; code?: string; lektion?: string; verben?: string; stapel?: string }) {
  const kind = KINDS.includes(art as SessionKind) ? (art as SessionKind) : "daily";
  const s = useLearnSession(kind, kind === "scenario" || kind === "prep" ? scenario.slice(0, 24) : "",
                            ["repair", "forms"].includes(kind) ? code.slice(0, 8) : "", ["pick", "rule", "relearn"].includes(kind) ? lektion.slice(0, 16) : "",
                            verben, kind === "deck" ? stapel.slice(0, 40) : "");
  if (s.error && !s.session) return <main><Failed message={s.error} retry={s.reload} /></main>;
  if (!s.session) return <main><Loading /></main>;
  if (s.result?.entry) {
    const e = s.result.entry;
    return (
      <main>
        <div className="done-hero" aria-hidden>{e.passed ? "⏭️" : "📘"}</div>
        <h1 className="center">{e.passed ? "Sitzt schon!" : "Dann lernen wir das"}</h1>
        <p className="center">{e.right} von {e.total} richtig.</p>
        <p>{e.passed
          ? <>Lektion {Number(e.lesson.slice(1))} überspringst du. Sie kommt ab morgen kurz zur Kontrolle in die Wiederholung.</>
          : <>Lektion {Number(e.lesson.slice(1))} steht jetzt als Tageslektion bereit.</>}</p>
        <a className="primary" href="/" style={{ textAlign: "center" }}>Weiter</a>
      </main>
    );
  }
  if (s.result && s.session && (s.session.kind === "scenario" || s.session.kind === "prep")) {
    const r = s.result, sc = s.session.scenario!;
    const prep = s.session.kind === "prep", fin = r.scenario?.done;
    return (
      <main>
        <div className="done-hero" aria-hidden>{prep ? "📚" : fin ? "🏅" : "🎭"}</div>
        <h1 className="center">{prep ? "Wörter geübt" : fin ? "Szenario geschafft!" : `Einheit ${(r.scenario?.unit ?? 0) + 1} von ${r.scenario?.units} geschafft`}</h1>
        <p className="center muted">{sc.title} · {r.pct} % richtig</p>
        {fin && r.can && <div className="card">✅ <b>Neu freigeschaltet:</b> {r.can}</div>}
        {r.top_error && <div className="card">🔧 Häufigster Fehler: <b>{r.top_error.code} · {ERROR_CODES[r.top_error.code] ?? r.top_error.label}</b> ({r.top_error.count}×)</div>}
        <RepeatSheet offer={s.offer} decide={s.decide} note={s.repeatNote} />
        {!fin && <a className="primary" href={learnHref("scenario", sc.id)} style={{ textAlign: "center" }}>
          ▶️ {prep ? "Jetzt das Szenario starten" : "Nächste Einheit"}</a>}
        <a className={fin ? "primary" : "secondary"} href="/weg" style={{ textAlign: "center" }}>Zum Weg</a>
      </main>
    );
  }
  if (s.result && s.session.kind === "words") {
    const r = s.result, left = r.words_left ?? 0;
    return (
      <main>
        <div className="done-hero" aria-hidden>{left ? "💧" : "🌳"}</div>
        <h1 className="center">{left ? "Runde geschafft!" : "Alles gegossen!"}</h1>
        <p className="center muted">{r.pct} % richtig</p>
        <p className="center">{left ? <>Heute noch empfohlen: <b>{words(left)}</b>. Du kannst jederzeit aufhören, sie laufen nicht weg.</>
          : "Heute ist kein Wort mehr dran."}</p>
        <RepeatSheet offer={s.offer} decide={s.decide} note={s.repeatNote} />
        {left > 0 && <a className="primary" href="/lernen?art=words" style={{ textAlign: "center" }}>💧 Nächste Runde</a>}
        <a className={left ? "secondary" : "primary"} href="/woerter" style={{ textAlign: "center" }}>Zu den Wörtern</a>
      </main>
    );
  }
  if (s.result && s.session.kind === "learn") {
    return (
      <main>
        <div className="done-hero" aria-hidden>🌱</div>
        <h1 className="center">Eingepflanzt!</h1>
        <p className="center">Deine Wörter stehen im Heft und kommen ab morgen in der Wiederholung wieder.</p>
        <a className="primary" href="/woerter/entdecken" style={{ textAlign: "center" }}>Weitere Wörter entdecken</a>
        <a className="secondary" href="/woerter" style={{ textAlign: "center" }}>Zu meinem Heft</a>
      </main>
    );
  }
  if (s.result && (s.session.kind === "forms" || s.session.kind === "deck")) {
    const forms = s.session.kind === "forms", left = s.result.left ?? 0, fresh = s.result.new ?? 0;
    const more = left > 0 || fresh > 0 || (forms && !!code);
    const again = forms ? formsHref(code, verben) : deckHref(stapel);
    return (
      <main>
        <div className="done-hero" aria-hidden>{left ? "💧" : "🌳"}</div>
        <h1 className="center">{left ? "Runde geschafft!" : "Alles gegossen!"}</h1>
        <p className="center muted">{s.session.deck?.title ? `${s.session.deck.title} · ` : ""}{s.result.pct} % richtig</p>
        {left > 0 && <p className="center">Heute noch dran: <b>{left}</b></p>}
        {fresh > 0 && <p className="center muted">Und {fresh === 1 ? "eine neue Karte" : `${fresh} neue Karten`}, wenn du magst.</p>}
        {more && <a className="primary" href={again} style={{ textAlign: "center" }}>{left ? "💧 Nächste Runde" : forms ? "🌱 Weitere Verben" : "🌱 Neue Karten lernen"}</a>}
        <a className={more ? "secondary" : "primary"} href={homeOf(kind)} style={{ textAlign: "center" }}>{forms ? "Zu den Formen" : "Zu den Stapeln"}</a>
      </main>
    );
  }
  if (s.result) {
    const r = s.result;
    return (
      <main>
        <div className="done-hero" aria-hidden>{r.repair && !r.repair.done ? "🔧" : r.check ? (r.check.passed ? "🏆" : "💪") : "🎉"}</div>
        <h1 className="center">{r.check ? (r.check.passed ? "Nachprüfung bestanden!" : "Fast – nächste Woche nochmal")
          : r.repair ? `${r.repair.done ? "Baustelle abgehakt" : "Fast repariert"}: ${s.session.repair?.label ?? ""}` : "¡Hecho!"}</h1>
        <div className="stat-row">
          <div className="stat"><b>{r.pct} %</b>richtig</div>
          <div className="stat"><b>{r.new_cards}</b>neue Karten</div>
          <div className="stat"><b>{r.due_tomorrow}</b>morgen fällig</div>
        </div>
        {r.can && <div className="card" style={{ marginTop: 12 }}>✅ <b>Neu freigeschaltet:</b> {r.can}</div>}
        {r.repair && !r.repair.done && <>
          <p>Zum Abhaken brauchst du {r.repair.goal} % richtig, und genau dieser Fehler darf kaum noch vorkommen.</p>
          <a className="primary" href={`/lernen?art=repair&code=${s.session.repair?.code}`} style={{ textAlign: "center" }}>🔧 Nochmal reparieren</a></>}
        {r.check && <p className="muted">Ziel waren {r.check.goal} %, du hattest {r.check.pct} %.</p>}
        {r.top_error && <div className="card">🔧 Häufigster Fehler heute: <b>{r.top_error.code} · {ERROR_CODES[r.top_error.code] ?? r.top_error.label}</b> ({r.top_error.count}×)</div>}
        {r.consolidate && <p>Morgen festigen wir diese Lektion noch einmal, bevor Neues kommt.</p>}
        <RepeatSheet offer={s.offer} decide={s.decide} note={s.repeatNote} />
        {homeOf(kind) === "/fortschritt"
          ? <a className={r.repair && !r.repair.done ? "secondary" : "primary"} href="/fortschritt" style={{ textAlign: "center" }}>Zum Fortschritt</a>
          : <a className="primary" href="/" style={{ textAlign: "center" }}>Fertig</a>}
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
        <a className="x" href={homeOf(kind)} aria-label="Pause – später weitermachen">✕</a>
        <div className="dots">{session.chapters.map((c, k) => <span key={c} className={`dot ${c === nowCh ? "now" : k < idx ? "past" : ""}`}>
          {CHAPTERS[c].e}{c === nowCh ? ` ${CHAPTERS[c].n}` : ""}</span>)}</div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={session.pos} aria-valuemax={session.tasks.length}>
        <div style={{ width: `${(100 * session.pos) / session.tasks.length}%` }} /></div>
      <div className="task-label">{CHAPTERS[nowCh].n.toUpperCase()} · {LABELS[task.type] ?? task.type}{task.test ? " · ohne Hilfen" : ""}{task.again ? " · nochmal" : ""}</div>
      {task.info && <div className="fb hint" style={{ marginTop: 0, marginBottom: 10 }}>{task.info}</div>}
      {s.error && <div className="error" role="alert">{s.error}</div>}
      {View ? <View key={`${session.pos}/${session.tasks.length}`} kind={task.type} item={task.item} test={task.test}
        last={s.last} busy={s.busy} send={s.send} cont={s.cont} speak={s.speak} way={s.way} />
        : <p>Unbekannter Aufgabentyp {task.type}</p>}
      <RepeatSheet offer={s.offer} decide={s.decide} note={s.repeatNote} />
    </main>
  );
}
