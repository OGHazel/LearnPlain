"use client";
// Tagessitzung: starten oder fortsetzen, Antwort an den Server, Rückmeldung, weiter.
// Bewertet wird auf dem Server; hier liegt nur der Ablauf.
import { useCallback, useEffect, useRef, useState } from "react";
import type { AnswerResult, LearnSessionData, SessionResult } from "@/models";
import * as learning from "@/services/learning";

const AUTO_NEXT_MS = 900;

export function useLearnSession() {
  const [session, setSession] = useState<LearnSessionData | null>(null);
  const [last, setLast] = useState<AnswerResult | null>(null);
  const [result, setResult] = useState<SessionResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(() => {
    setError("");
    learning.startSession().then(setSession).catch(e => {
      if (e.status === 409) { window.location.href = "/"; return; }
      setError(e.message);
    });
  }, []);
  useEffect(() => { load(); return () => { if (timer.current) clearTimeout(timer.current); }; }, [load]);

  const cont = useCallback(async () => {
    if (!session) return;
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    try { setSession(await learning.getSession(session.id)); setLast(null); }
    catch (e: any) { setError(e.message); }
  }, [session]);

  async function send(value: Record<string, unknown>): Promise<AnswerResult | null> {
    if (!session || busy) return null;
    setBusy(true); setError("");
    try {
      const r = await learning.answer(session.id, session.pos, value);
      setLast(r);
      if (r.finished) setResult(r.result);
      else if (r.done && r.ok !== false) timer.current = setTimeout(() => { cont(); }, r.ok === null ? 0 : AUTO_NEXT_MS);
      return r;
    } catch (e: any) {
      setError(e.status === 409 ? "Die Sitzung wurde woanders weiterbearbeitet – lade neu …" : e.message);
      if (e.status === 409) setTimeout(load, 800);
      return null;
    } finally { setBusy(false); }
  }

  const task = session && !result ? session.tasks[session.pos] : undefined;
  return { session, task, last, result, error, busy, send, cont, reload: load, speak: learning.speak };
}
