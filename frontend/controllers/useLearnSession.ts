"use client";
// Tagessitzung: starten oder fortsetzen, Antwort an den Server, Rückmeldung, weiter.
// Bewertet wird auf dem Server; hier liegt nur der Ablauf.
import { useCallback, useEffect, useRef, useState } from "react";
import type { AnswerResult, LearnSessionData, RepeatOffer, SessionKind, SessionResult } from "@/models";
import * as learning from "@/services/learning";
import { speechWay, type SpeechWay } from "./useSpeaking";

const AUTO_NEXT_MS = 900;

export function useLearnSession(kind: SessionKind = "daily", scenario = "", code = "", lesson = "") {
  const [session, setSession] = useState<LearnSessionData | null>(null);
  const [last, setLast] = useState<AnswerResult | null>(null);
  const [result, setResult] = useState<SessionResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [way, setWay] = useState<SpeechWay>("none");
  // Nachschub zu schwach: „Lektion wiederholen?“ – Ja macht sie zur nächsten Tageslektion
  const [offer, setOffer] = useState<RepeatOffer | null>(null);
  const [repeatNote, setRepeatNote] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(() => {
    setError("");
    speechWay().then(w => { setWay(w); return learning.startSession(kind, scenario, code, w !== "none", lesson); }).then(setSession).catch(e => {
      if (e.status === 409) { window.location.href = "/"; return; }
      setError(e.message);
    });
  }, [kind, scenario, code, lesson]);
  useEffect(() => { load(); return () => { if (timer.current) clearTimeout(timer.current); }; }, [load]);

  const cont = useCallback(async () => {
    if (!session) return;
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    try { setSession(await learning.getSession(session.id)); setLast(null); }
    catch (e: any) { setError(e.message); }
  }, [session]);

  async function send(value: Record<string, unknown> | Blob): Promise<AnswerResult | null> {
    if (!session || busy) return null;
    setBusy(true); setError("");
    try {
      const r = value instanceof Blob ? await learning.answerSpeech(session.id, session.pos, value)
                                      : await learning.answer(session.id, session.pos, value);
      setLast(r);
      if (r.offer) setOffer(r.offer);
      if (r.finished) setResult(r.result);
      else if (r.done && r.ok !== false) timer.current = setTimeout(() => { cont(); }, r.ok === null ? 0 : AUTO_NEXT_MS);
      return r;
    } catch (e: any) {
      setError(e.status === 409 ? "Die Sitzung wurde woanders weiterbearbeitet – lade neu …"
        : e.status === 503 ? `${e.message} Probier es mit „Ohne Mikrofon“ oder später nochmal.` : e.message);
      if (e.status === 409) setTimeout(load, 800);
      return null;
    } finally { setBusy(false); }
  }

  async function decide(yes: boolean) {
    const o = offer;
    setOffer(null);
    if (!yes || !o) return;
    try { await learning.repeatLesson(o.lesson); setRepeatNote(`„${o.title}“ kommt als nächste Tageslektion.`); }
    catch (e: any) { setError(e.message); }
  }

  const task = session && !result ? session.tasks[session.pos] : undefined;
  return { session, task, last, result, error, busy, send, cont, reload: load, speak: learning.speak, offer, decide, repeatNote, way };
}
