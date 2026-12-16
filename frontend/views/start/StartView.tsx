"use client";
import { usePlacement } from "@/controllers/usePlacement";

export default function StartView() {
  const p = usePlacement();
  return (
    <main>
      {p.error && <div className="error" role="alert">{p.error}
        {p.phase === "quiz" && <button className="secondary" onClick={p.retry}>Nochmal senden</button>}</div>}
      {p.phase === "intro" && <>
        <div className="done-hero" aria-hidden>🇪🇸</div>
        <h1 className="center">¡Bienvenido!</h1>
        <p>Ein Jahr in Valencia beginnt. Jeden Tag ein Knopf, etwa 15 Minuten: Wiederholen, Neues, Üben, Anwenden.</p>
        <p>Zuerst sieben kurze Fragen, damit du nicht bei Null anfangen musst, wenn du schon etwas kannst.
          Bei „Weiß ich nicht“ ist das völlig in Ordnung.</p>
        <button className="primary" disabled={p.busy} onClick={p.begin}>Los geht&apos;s</button>
      </>}
      {p.phase === "quiz" && p.question && <>
        <div className="task-label">Einstufung · Frage {p.index + 1} von {p.total}</div>
        <div className="bar"><div style={{ width: `${(100 * p.index) / p.total}%` }} /></div>
        <div className="prompt">{p.question.s}</div>
        {p.question.o.map((o, k) => <button key={k} className={`btn ${p.picked === k ? "selected" : ""}`} disabled={p.picked !== null || p.busy}
          onClick={() => p.choose(k)}>{o}</button>)}
        <button className="btn" disabled={p.picked !== null || p.busy} onClick={() => p.choose(null)}>🤷 Weiß ich nicht</button>
      </>}
      {p.phase === "result" && p.result && <>
        <div className="done-hero" aria-hidden>🎯</div>
        <h1 className="center">Eingestuft!</h1>
        {p.result.start
          ? <p>Du startest mit <b>Lektion {Number(p.result.start.slice(1))}</b>.
              {p.result.skipped.length > 0 && <> Die {p.result.skipped.length} Lektionen davor kommen ab morgen kurz zur Kontrolle in die Wiederholung.</>}</p>
          : <p>Alle Lektionen sitzen schon. Sie kommen zur Kontrolle in die Wiederholung, in einer Woche wartet die Nachprüfung.</p>}
        <a className="primary center" href="/" style={{ textAlign: "center" }}>Zu „Heute“</a>
      </>}
    </main>
  );
}
