"use client";
// Sprechen: Schalter „Ich kann gerade sprechen“ (pro Browser gemerkt), gewählter Weg und Aufnahme.
// Weg: Aussprache-Dienst (Server bewertet die Aufnahme) > Spracherkennung des Browsers > keiner (Diktat).
import { useEffect, useRef, useState } from "react";
import * as speech from "@/services/speech";

const KEY = "lp.speak";
export type SpeechWay = "server" | "browser" | "none";

function stored(): boolean {
  try { return localStorage.getItem(KEY) !== "off"; } catch { return true; }
}

/** Für den Sitzungsstart: Sprech-Aufgaben nur, wenn eingeschaltet und ein Weg zum Prüfen da ist. */
export async function speechWay(): Promise<SpeechWay> {
  if (!stored() || !speech.canRecord()) return speech.canRecognize() && stored() ? "browser" : "none";
  const h = await speech.health().catch(() => null);
  if (h?.assess) return "server";
  return speech.canRecognize() ? "browser" : "none";
}

export function useSpeakingSwitch() {
  const [on, setOn] = useState(true);
  useEffect(() => { setOn(stored()); }, []);
  function toggle() {
    const next = !on;
    setOn(next);
    try { localStorage.setItem(KEY, next ? "on" : "off"); } catch { /* privater Modus: nur für diese Seite */ }
  }
  return { on, toggle };
}

/** Aufnahme über MediaRecorder, Ergebnis als WAV; ohne Dienst Erkennung über den Browser. */
export function useRecorder() {
  const [state, setState] = useState<"idle" | "rec" | "busy">("idle");
  const [error, setError] = useState("");
  const rec = useRef<MediaRecorder | null>(null);
  const recog = useRef<{ stop: () => void } | null>(null);

  async function record(): Promise<Blob | null> {
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const m = new MediaRecorder(stream);
      rec.current = m;
      const done = new Promise<Blob>(res => { m.onstop = () => res(new Blob(chunks, { type: m.mimeType })); });
      m.ondataavailable = e => chunks.push(e.data);
      m.start();
      setState("rec");
      const raw = await done;
      stream.getTracks().forEach(t => t.stop());
      setState("busy");
      return await speech.toWav(raw);
    } catch (e: any) {
      setError(e?.name === "NotAllowedError" ? "Mikrofon nicht erlaubt – in den Browser-Einstellungen freigeben." : e.message);
      setState("idle");
      return null;
    }
  }
  async function listen(): Promise<string | null> {
    setError("");
    const r = speech.recognize();
    recog.current = r;
    setState("rec");
    try { return await r.result; } catch (e: any) { setError(e.message); return null; } finally { setState("idle"); }
  }
  /** Rollenspiel per Stimme: gesprochene Antwort als Text (Dienst oder Browser), bewertet wird sie wie getippt. */
  async function dictate(way: SpeechWay): Promise<string | null> {
    if (way === "server") {
      const wav = await record();
      if (!wav) return null;
      try { return (await speech.stt(wav)).text; } catch (e: any) { setError(e.message); return null; } finally { setState("idle"); }
    }
    return way === "browser" ? listen() : null;
  }
  function stop() { rec.current?.state === "recording" && rec.current.stop(); recog.current?.stop(); }
  const reset = () => setState("idle");
  return { state, error, record, listen, dictate, stop, reset };
}
