"use client";
// Kleiner Bedienzustand einzelner Aufgaben (Eingabe, Kacheln, markierte Wörter).
// Bewertet wird nicht hier, sondern auf dem Server.
import { useRef, useState } from "react";

/** Texteingabe mit Akzentleiste: fügt Zeichen an der Cursorposition ein. */
export function useTextInput() {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  function insert(ch: string) {
    const el = ref.current;
    const p = el?.selectionStart ?? value.length;
    const v = value.slice(0, p) + ch + value.slice(p);
    setValue(v);
    requestAnimationFrame(() => { el?.focus(); el?.setSelectionRange(p + ch.length, p + ch.length); });
  }
  return { value, setValue, ref, insert, select: () => ref.current?.select() };
}

/** Auswahl mit mehreren Versuchen: falsche Optionen bleiben markiert. */
export function useMarks() {
  const [wrong, setWrong] = useState<number[]>([]);
  const [right, setRight] = useState<number | null>(null);
  return { wrong, right, markWrong: (k: number) => setWrong(w => [...w, k]), markRight: setRight };
}

/** Satzbau: Kacheln aus dem Vorrat in die Antwort legen und zurück. */
export function useTiles(tiles: string[]) {
  const [built, setBuilt] = useState<number[]>([]);
  return {
    built, pool: tiles.map((_, k) => k).filter(k => !built.includes(k)),
    add: (k: number) => setBuilt(b => [...b, k]), remove: (j: number) => setBuilt(b => b.filter((_, x) => x !== j)),
    words: built.map(k => tiles[k]), reset: () => setBuilt([]),
  };
}

/** Beobachten: gesuchte Wörter im Text antippen. */
export function useNotice(text: string, targets: string[]) {
  const clean = (w: string) => w.toLowerCase().replace(/[¿?¡!.,—;:]/g, "");
  const words = text.split(" ");
  const isTarget = (w: string) => targets.includes(clean(w));
  const total = words.filter(isTarget).length;
  const [found, setFound] = useState<number[]>([]);
  const [miss, setMiss] = useState<number | null>(null);
  const [reveal, setReveal] = useState(false);
  function tap(k: number) {
    if (found.includes(k)) return;
    if (isTarget(words[k])) setFound(f => [...f, k]);
    else { setMiss(k); setTimeout(() => setMiss(null), 450); }
  }
  const done = reveal || found.length >= total;
  return { words, isTarget, found, miss, total, tap, done, showAll: () => setReveal(true), reveal };
}

/** Schreiben: Text plus angetippte Fehlerarten der Selbstkorrektur. */
export function useWriteDraft() {
  const input = useTextInput();
  const [codes, setCodes] = useState<string[]>([]);
  const toggle = (c: string) => setCodes(cs => cs.includes(c) ? cs.filter(x => x !== c) : [...cs, c]);
  return { ...input, codes, toggle };
}

/** Live-Checkliste beim Schreiben (nur Anzeige; gewertet wird auf dem Server). */
export function liveChecks(w: { minSent: number; req: { label: string; re: string; min?: number; neg?: boolean }[] }, text: string) {
  const n = text.split(/[.!?]+/).filter(x => x.trim().length > 2).length;
  const out = [{ ok: n >= w.minSent, label: `${w.minSent}+ Sätze (bisher: ${n})` }];
  for (const q of w.req) {
    let hits = 0;
    try { hits = (text.match(new RegExp(q.re, "giu")) || []).length; } catch { hits = 0; }
    out.push({ ok: q.neg ? hits === 0 : hits >= (q.min || 1), label: q.label });
  }
  return out;
}

/** Lesen: Fragen nacheinander, nach jeder Antwort kurz die Lösung zeigen. */
export function useReadQuiz() {
  const [qi, setQi] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  return { qi, picked, setPicked, next: () => { setQi(q => q + 1); setPicked(null); } };
}

/** Umdrehen: erst Spanisch, auf Tipp die Bedeutung. */
export function useReveal() {
  const [shown, setShown] = useState(false);
  return { shown, show: () => setShown(true) };
}
