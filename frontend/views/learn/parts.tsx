"use client";
// Gemeinsame Bausteine der Aufgaben: Akzentleiste, Rückmeldung, Weiter-Knopf.
import type { AnswerResult } from "@/models";
import { ERROR_CODES } from "@/models";

export type TaskProps = {
  item: Record<string, any>; test?: boolean; last: AnswerResult | null; busy: boolean;
  send: (v: Record<string, unknown> | Blob) => Promise<AnswerResult | null>; cont: () => void; speak: (t: string, url?: string | null, wait?: boolean) => unknown;
  way?: "server" | "browser" | "none";
};

const ACCENTS = ["á", "é", "í", "ó", "ú", "ñ", "ü", "¿", "¡"];

export function AccentBar({ insert }: { insert: (c: string) => void }) {
  return <div className="accents" aria-label="Sonderzeichen">
    {ACCENTS.map(c => <button key={c} type="button" onMouseDown={e => e.preventDefault()} onClick={() => insert(c)}>{c}</button>)}
  </div>;
}

/** Rückmeldung zur letzten Antwort. Bei falscher, abgeschlossener Aufgabe mit Weiter-Knopf. */
export function FeedbackBox({ last, cont }: { last: AnswerResult | null; cont: () => void }) {
  if (!last || last.ok === null) return null;
  const f = last.feedback;
  const cls = last.ok === true ? (f.accent ? "hint" : "ok") : last.done ? "bad" : "hint";
  return (
    <div role="status" aria-live="polite">
      <div className={`fb ${cls}`}>
        {last.ok === true && <b>{f.near ? "Fast – kleiner Tippfehler. " : f.accent ? "Richtig – achte auf die Akzente. " : f.plain ? "Richtig! " : "¡Correcto! "}</b>}
        {last.ok === true && f.other && f.exact && <>Passt auch. Gesucht war: <b>{f.exact}</b>. </>}
        {last.ok === true && (f.accent || f.near) && f.exact && <>Genau: <b>{f.exact}</b>. </>}
        {last.ok === false && last.done && f.exact && <>Richtig wäre: <b>{f.exact}</b>. </>}
        {f.hint && <span>{f.hint} </span>}
        {f.rule && <div>📏 {f.rule}</div>}
        {f.why && <div>{f.why}</div>}
        {f.note && <div className="muted">{f.note}</div>}
      </div>
      {last.done && (last.ok === false || f.plain) && <button className="primary" autoFocus onClick={cont}>Weiter</button>}
    </div>
  );
}

export function codeName(c: string) { return `${c} · ${ERROR_CODES[c] ?? c}`; }
