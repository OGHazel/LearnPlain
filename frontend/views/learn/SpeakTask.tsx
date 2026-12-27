"use client";
// Sprech-Aufgaben: 🦜 Papagei (nachsprechen), ⚔️ Minimalpaar (das richtige Wort sagen), 🗣️ Wort sagen.
// Mit Aussprache-Dienst geht die Aufnahme an den Server, ohne ihn die Spracherkennung des Browsers.
import { useRecorder } from "@/controllers/useSpeaking";
import EsText from "@/views/layout/EsText";
import type { TaskProps } from "./parts";

const STATUS = { g: "ok", y: "hint", r: "bad" } as const;

export default function SpeakTask({ kind, item, last, busy, send, cont, speak, way = "browser" }: TaskProps & { kind: string }) {
  const r = useRecorder();
  const f = last?.feedback ?? {};
  const done = !!last?.done;

  async function go() {
    if (r.state === "rec") { r.stop(); return; }
    if (way === "server") {
      const wav = await r.record();
      r.reset();
      if (wav) await send(wav);
    } else {
      const text = await r.listen();
      if (text !== null) await send({ transcript: text });
    }
  }

  return (
    <div>
      {kind === "parrot" && <>
        <div className="task-title">🦜 Hören und nachsprechen</div>
        <div className="prompt"><EsText text={item.es} speak={speak} /> <button className="tool" aria-label="Vorlesen" onClick={() => speak(item.es)}>🔊</button></div>
        <div className="muted">{item.de}</div>
      </>}
      {kind === "pair" && <>
        <div className="task-title">⚔️ Minimalpaar – sag genau dieses Wort</div>
        <div className="row pair">
          {(["a", "b"] as const).map(k => <div key={k} className={`card grow center ${item[k].es === item.say ? "target" : "muted"}`}>
            <div style={{ fontSize: 28 }} aria-hidden>{item[k].e}</div><b>{item[k].es}</b><div className="small">{item[k].de}</div>
            <button className="tool" aria-label={`${item[k].es} vorlesen`} onClick={() => speak(item[k].es)}>🔊</button></div>)}
        </div>
        <div className="prompt">Sag: <b>{item.say}</b></div>
      </>}
      {kind === "vsay" && <>
        <div className="task-title">🗣️ Sag es auf Spanisch</div>
        <div className="prompt">{item.emoji} {item.de}</div>
      </>}

      {!done && <>
        <button className="primary mic" disabled={busy || r.state === "busy"} onClick={go} aria-pressed={r.state === "rec"}>
          {r.state === "rec" ? "⏹️ Fertig" : r.state === "busy" ? "…" : "🎤 Aufnehmen"}</button>
        {way === "browser" && <p className="muted small">Ohne Aussprache-Dienst prüft die Spracherkennung des Browsers nur die Wörter, nicht die Laute.</p>}
      </>}
      {r.error && <div className="error" role="alert">{r.error}</div>}

      {last && last.ok !== null && <div role="status" aria-live="polite">
        {f.score !== undefined && <div className={`fb ${last.ok ? "ok" : "hint"}`}>
          <b>{f.score} / 100</b>{" "}
          {(f.words ?? []).map((w: any, k: number) => <span key={k} className={`w-${STATUS[w.status as "g" | "y" | "r"] ?? "ok"}`}>{w.w} </span>)}
          {(f.issues ?? []).slice(0, 2).map((x: any, k: number) => <div key={k} className="small">„{x.word}“: {x.g} klang wie [{x.got}]</div>)}
        </div>}
        {f.score === undefined && <div className={`fb ${last.ok ? "ok" : done ? "bad" : "hint"}`}>
          {last.ok ? "¡Muy bien! " : f.unsure ? "Nicht eindeutig – nochmal deutlich. " : "Noch nicht. "}
          {f.heard && <>Verstanden: <b>{f.heard}</b>. </>}
          {last.ok && f.other && f.exact && <>Passt auch. Gesucht war: <b>{f.exact}</b></>}
          {!last.ok && done && f.exact && <>Richtig: <b>{f.exact}</b></>}
        </div>}
        {!last.ok && !done && <p className="small muted">Nochmal aufnehmen – hör dir das Vorbild mit 🔊 an.</p>}
        {done && last.ok === false && <button className="primary" autoFocus onClick={cont}>Weiter</button>}
      </div>}
    </div>
  );
}

/** Diktat: Satz hören und tippen (ohne Mikrofon statt Nachsprechen). */
export function DictTask({ item, last, busy, send, cont, speak }: TaskProps & { kind: string }) {
  return (
    <div>
      <div className="task-title">✍️ Diktat – hör zu und schreib mit</div>
      <button className="secondary" onClick={() => speak(item.es)}>🔊 Satz anhören</button>
      <form onSubmit={e => { e.preventDefault(); const t = new FormData(e.currentTarget).get("t"); if (t) send({ text: String(t) }); }}>
        <input name="t" placeholder="Was hast du gehört?" autoComplete="off" autoCapitalize="off" spellCheck={false}
          aria-label="Gehörter Satz" disabled={busy || !!last?.done} />
        {!last?.done && <button className="primary" type="submit" disabled={busy}>Prüfen</button>}
      </form>
      {last?.done && <div className={`fb ${last.ok ? "ok" : "bad"}`} role="status">
        {last.ok ? "¡Correcto! " : "Richtig wäre: "}<b><EsText text={last.feedback.exact ?? ""} speak={speak} /></b><div className="muted small">{item.de}</div></div>}
      {last?.done && last.ok === false && <button className="primary" autoFocus onClick={cont}>Weiter</button>}
    </div>
  );
}
