"use client";
// Rollenspiel als Chat: Das Gegenüber spricht, du antwortest per Auswahl oder frei getippt.
// Bewertet wird jeder Schritt auf dem Server; in der Generalprobe ohne Auswahl und ohne Tipps.
import { useEffect, useMemo, useRef, useState } from "react";
import { useSpeakLines } from "@/controllers/learn/autoplay";
import { useRecorder } from "@/controllers/useSpeaking";
import EsText from "@/views/layout/EsText";
import { AccentBar, type TaskProps } from "./parts";

type Step = { who?: string; es?: string; de?: string; you?: "type" | "choice"; q?: string; hint?: string; o?: string[]; o_de?: string[] };
type Said = { k: number; text: string; ok: boolean | null; model?: string };

export default function RoleTask({ item, test, last, busy, send, cont, speak, way = "none" }: TaskProps & { kind: string }) {
  const mic = useRecorder();
  const steps = item.steps as Step[];
  const [at, setAt] = useState<number | null>(item.at ?? null);
  const [said, setSaid] = useState<Said[]>([]);
  const [text, setText] = useState("");
  const [note, setNote] = useState<{ cls: string; msg: string } | null>(null);
  const [showDe, setShowDe] = useState<Record<number, boolean>>({});
  const input = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const shownUntil = at ?? steps.length;
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [shownUntil, said.length]);
  const partnerLines = useMemo(() => steps.slice(0, shownUntil + 1).filter(s => s.who && s.es).map(s => s.es!), [steps, shownUntil]);
  useSpeakLines(partnerLines, speak);

  async function answer(value: Record<string, unknown>, shown: string) {
    if (at === null) return;
    const r = await send({ step: at, ...value });
    if (!r) return;
    const f = r.feedback;
    if (!f.step_done) {   // nochmal: Tipp (Rollenspiel) oder Rückmeldung zur falschen Option
      setNote({ cls: "hint", msg: f.fb || `🤔 Dein Gegenüber schaut fragend. ${f.hint ?? ""}` });
      return;
    }
    setSaid(s => [...s, { k: at, text: shown, ok: r.ok, model: f.model }]);
    setText(""); setNote(null);
    setAt(f.next_step ?? null);
  }

  const step = at !== null ? steps[at] : null;
  const choices = step?.you === "choice" && !test && step.o ? step.o : null;
  return (
    <div>
      <div className="task-title">🎭 {item.title}{test ? " – ohne Auswahl, ohne Tipps" : ""}</div>
      <div className="chat">
        {steps.slice(0, shownUntil + 1).map((st, k) => {
          if (st.who) return (
            <div key={k} className="bubble">
              <div className="muted small">{st.who || item.partner}</div>
              <EsText text={st.es ?? ""} speak={speak} />{" "}
              <button className="tool" aria-label="Vorlesen" onClick={() => speak(st.es ?? "")}>🔊</button>
              <button className="tool" aria-label="Übersetzung" onClick={() => setShowDe(d => ({ ...d, [k]: !d[k] }))}>🇩🇪</button>
              {showDe[k] && <div className="muted small">{st.de}</div>}
            </div>);
          const mine = said.find(x => x.k === k);
          if (!mine) return null;
          return (
            <div key={k}>
              <div className="bubble me">{mine.text}</div>
              {mine.ok
                ? mine.model && mine.model.toLowerCase() !== mine.text.toLowerCase() && <div className="deline muted small">So sagt man es auch: {mine.model}</div>
                : <div className="fb bad">So hätte es geklappt: <b>{mine.model}</b></div>}
            </div>);
        })}
        <div ref={end} />
      </div>
      {step && <>
        <div className="question">🙋 {step.q}</div>
        {choices
          ? choices.map((o, n) => <button key={n} className="btn" disabled={busy} onClick={() => answer({ o: n }, o)}>{o}
              {step.o_de?.[n] && <span className="muted small"> · {step.o_de[n]}</span>}</button>)
          : <form onSubmit={e => { e.preventDefault(); if (text.trim()) answer({ text }, text.trim()); }}>
              {!test && step.hint && <details className="small muted"><summary>💡 Tipp</summary>{step.hint}</details>}
              <input ref={input} value={text} onChange={e => setText(e.target.value)} placeholder="Auf Spanisch antworten …"
                autoComplete="off" autoCapitalize="off" spellCheck={false} aria-label="Deine Antwort" disabled={busy} />
              <AccentBar insert={c => { setText(t => t + c); input.current?.focus(); }} />
              {way !== "none" && <button type="button" className="secondary" disabled={busy || mic.state === "busy"}
                aria-pressed={mic.state === "rec"}
                onClick={async () => { if (mic.state === "rec") { mic.stop(); return; } const t = await mic.dictate(way); if (t) setText(t); }}>
                {mic.state === "rec" ? "⏹️ Fertig" : "🎤 Sprechen statt tippen"}</button>}
              {mic.error && <div className="error" role="alert">{mic.error}</div>}
              <button className="primary" type="submit" disabled={busy || !text.trim()}>Antworten</button>
            </form>}
        {note && <div className={`fb ${note.cls}`} role="status">{note.msg}</div>}
      </>}
      {at === null && last?.done && <button className="primary" autoFocus onClick={cont}>
        {test ? "Generalprobe abschließen" : "Rollenspiel abschließen"}</button>}
    </div>
  );
}
