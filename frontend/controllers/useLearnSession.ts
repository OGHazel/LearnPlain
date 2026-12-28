"use client";
// Tagessitzung: starten oder fortsetzen, Antwort an den Server, Rückmeldung, weiter.
// Bewertet wird auf dem Server; hier liegt nur der Ablauf.
import { useCallback, useEffect, useRef, useState } from "react";
import type { AnswerResult, LearnSessionData, RepeatOffer, SessionKind, SessionResult } from "@/models";
import * as learning from "@/services/learning";
import { autoplay } from "@/services/tempo";
import { autoText } from "./learn/autoplay";
import { speechWay, type SpeechWay } from "./useSpeaking";

const AUTO_NEXT_MS = 900;

// Wo eine Runde herkommt: dorthin führen ✕, „Fertig“ und der Hinweis, dass nichts mehr dran ist
const HOME: Partial<Record<SessionKind, string>> = {
  words: "/woerter", learn: "/woerter/entdecken", forms: "/woerter/formen", deck: "/woerter/stapel",
  repair: "/fortschritt", rule: "/fortschritt", relearn: "/fortschritt",
};
export const homeOf = (kind: SessionKind) => HOME[kind] ?? "/";

export function useLearnSession(kind: SessionKind = "daily", scenario = "", code = "", lesson = "", scope = "", deck = "") {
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
  const ending = useRef<SessionResult | null>(null);   // Ergebnis, das noch wartet, bis die letzte Erklärung gelesen ist
  const advance = useRef(0);   // zählt Weiterschalten; ein spät fertiger Satz schaltet nicht doppelt weiter

  const load = useCallback(() => {
    setError("");
    speechWay().then(w => { setWay(w);
      return learning.startSession(kind, { scenario, code, speak: w !== "none", lesson, scope: scope === "all" ? "all" : "mine", deck }); }).then(setSession).catch(e => {
      if (e.status === 409) { window.location.href = homeOf(kind); return; }
      setError(e.message);
    });
  }, [kind, scenario, code, lesson, scope, deck]);
  useEffect(() => { load(); return () => { if (timer.current) clearTimeout(timer.current); }; }, [load]);

  const cont = useCallback(async () => {
    if (!session) return;
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    advance.current++;
    if (ending.current) { setResult(ending.current); return; }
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
      const read = !!r.feedback?.plain && task?.type !== "qa";
      if (r.finished) { if (read) ending.current = r.result; else setResult(r.result); }
      const say = r.feedback?.say && autoplay() ? r.feedback.say : "";
      if (!r.finished && r.done && r.ok !== false && !read) {
        if (task?.type === "role" && autoplay()) {   // Schlusssatz des Gegenübers erst ausklingen lassen
          const mine = advance.current;
          setTimeout(() => learning.whenQuiet().then(() => { if (advance.current === mine) cont(); }), 300);
        } else if (say) {   // erst den vollständigen Satz zu Ende sprechen, dann weiter
          const mine = advance.current;
          learning.speak(say, null, true).then(() => {
            if (advance.current === mine) timer.current = setTimeout(() => { cont(); }, 300);
          });
        } else timer.current = setTimeout(() => { cont(); }, r.ok === null ? 0 : AUTO_NEXT_MS);
      } else if (say) learning.speak(say);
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
  // Neue Aufgabe: spanischen Text einmal vorlesen (nur was ohnehin zu sehen ist, keine Lösung)
  const spokenAt = useRef("");
  useEffect(() => {
    if (!session || !task) return;
    const key = `${session.id}/${session.pos}`;
    if (spokenAt.current === key) return;
    spokenAt.current = key;
    const text = autoplay() ? autoText(task) : null;
    if (text) learning.speak(text);
  }, [session, task]);
  return { session, task, last, result, error, busy, send, cont, reload: load, speak: learning.speak, offer, decide, repeatNote, way };
}
