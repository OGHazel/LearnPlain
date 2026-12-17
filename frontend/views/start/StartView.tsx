"use client";
import { usePlacement } from "@/controllers/usePlacement";
import type { PlacementMode } from "@/models";

const lessonNo = (id: string) => Number(id.slice(1));

export default function StartView({ mode = "quick" }: { mode?: PlacementMode }) {
  const p = usePlacement(mode);
  return (
    <main>
      {p.error && <div className="error" role="alert">{p.error}
        {p.phase === "quiz" && <button className="secondary" onClick={p.retry}>Nochmal senden</button>}</div>}
      {p.phase === "intro" && mode === "quick" && <>
        <div className="done-hero" aria-hidden>🇪🇸</div>
        <h1 className="center">¡Bienvenido!</h1>
        <p>Ein Jahr in Valencia beginnt. Jeden Tag ein Knopf, etwa 15 Minuten: Wiederholen, Neues, Üben, Anwenden.</p>
        <p>Zuerst ein Schnelldurchlauf mit 15 kurzen Fragen ab Lektion 1. Was du schon kannst, überspringst du;
          alles andere prüft die App, wenn es dran ist. „Weiß ich nicht“ ist völlig in Ordnung.</p>
        <button className="primary" disabled={p.busy} onClick={p.begin}>Los geht&apos;s</button>
      </>}
      {p.phase === "intro" && mode === "open" && <>
        <div className="done-hero" aria-hidden>📝</div>
        <h1 className="center">Einstufung wiederholen</h1>
        <p>Alle Fragen zu Lektionen, die du noch nicht gelernt hast. Was komplett richtig ist, überspringst du.</p>
        <button className="primary" disabled={p.busy} onClick={p.begin}>Test starten</button>
        <a className="secondary center" href="/fortschritt" style={{ textAlign: "center" }}>Zurück</a>
      </>}
      {p.phase === "quiz" && p.question && <>
        <div className="task-label">{mode === "quick" ? "Schnelldurchlauf" : "Einstufung"} · Frage {p.index + 1} von {p.total}</div>
        <div className="bar"><div style={{ width: `${(100 * p.index) / p.total}%` }} /></div>
        <div className="prompt">{p.question.s}</div>
        {p.question.o.map((o, k) => <button key={k} className={`btn ${p.picked === k ? "selected" : ""}`} disabled={p.picked !== null || p.busy}
          onClick={() => p.choose(k)}>{o}</button>)}
        <button className="btn" disabled={p.picked !== null || p.busy} onClick={() => p.choose(null)}>🤷 Weiß ich nicht</button>
      </>}
      {p.phase === "result" && p.result && <>
        <div className="done-hero" aria-hidden>🎯</div>
        <h1 className="center">{mode === "quick" ? "Eingestuft!" : "Fertig!"}</h1>
        {p.result.recognized.length > 0
          ? <p>Erkannt: <b>{p.result.recognized.map(id => `Lektion ${lessonNo(id)}`).join(", ")}</b>. Diese Lektionen
              überspringst du; sie kommen ab morgen kurz zur Kontrolle in die Wiederholung.</p>
          : <p>Noch keine Lektion komplett erkannt. Kein Problem: Die App prüft jede Lektion, wenn sie dran ist.</p>}
        {p.result.start
          ? <p>Weiter geht es mit <b>Lektion {lessonNo(p.result.start)}</b>.</p>
          : <p>Alle Lektionen sitzen. In einer Woche wartet die Nachprüfung.</p>}
        <a className="primary center" href="/" style={{ textAlign: "center" }}>Zu „Heute“</a>
      </>}
    </main>
  );
}
