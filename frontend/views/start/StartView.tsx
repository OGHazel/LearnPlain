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
        <p>Zuerst ein Schnelldurchlauf quer durch den Kurs, bis zu drei kurze Fragen je Lektion. Zwei richtige, und du
          überspringst sie; alles andere prüft die App, wenn es dran ist. „Weiß ich nicht“ ist völlig in Ordnung.</p>
        <button className="primary" disabled={p.busy} onClick={p.begin}>Los geht&apos;s</button>
      </>}
      {p.phase === "intro" && mode === "open" && <>
        <div className="done-hero" aria-hidden>📝</div>
        <h1 className="center">Einstufung wiederholen</h1>
        <p>Bis zu drei Fragen zu jeder Lektion, die du noch nicht gelernt hast. Zwei richtige, und du überspringst sie.</p>
        <button className="primary" disabled={p.busy} onClick={p.begin}>Test starten</button>
        <a className="secondary center" href="/fortschritt" style={{ textAlign: "center" }}>Zurück</a>
      </>}
      {p.phase === "quiz" && p.now?.question && <>
        <div className="task-label">{mode === "quick" ? "Schnelldurchlauf" : "Einstufung"} · Lektion {p.now.lesson} von {p.now.lessons} · Frage {p.now.number} von {p.now.per_lesson}</div>
        <div className="bar"><div style={{ width: `${(100 * (p.now.lesson - 1)) / p.now.lessons}%` }} /></div>
        <div className="prompt">{p.now.question.s}</div>
        {p.now.question.o.map((o, k) => <button key={k} className={`btn ${p.picked === k ? "selected" : ""}`} disabled={p.picked !== null || p.busy}
          onClick={() => p.choose(k)}>{o}</button>)}
        <button className="btn" disabled={p.picked !== null || p.busy} onClick={() => p.choose(null)}>🤷 Weiß ich nicht</button>
      </>}
      {p.phase === "result" && p.result && <>
        <div className="done-hero" aria-hidden>🎯</div>
        <h1 className="center">{mode === "quick" ? "Eingestuft!" : "Fertig!"}</h1>
        {p.result.recognized.length > 0
          ? <p>Erkannt: <b>{p.result.recognized.map(id => `Lektion ${lessonNo(id)}`).join(", ")}</b>. Diese Lektionen
              überspringst du; sie kommen ab morgen kurz zur Kontrolle in die Wiederholung.</p>
          : <p>Noch keine Lektion erkannt. Kein Problem: Die App prüft jede Lektion, wenn sie dran ist.</p>}
        {p.result.start
          ? <p>Weiter geht es mit <b>Lektion {lessonNo(p.result.start)}</b>.</p>
          : <p>Alle Lektionen sitzen. In einer Woche wartet die Nachprüfung.</p>}
        <a className="primary center" href="/" style={{ textAlign: "center" }}>Zu „Heute“</a>
      </>}
    </main>
  );
}
