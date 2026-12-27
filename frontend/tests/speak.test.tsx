// Aufgabe 13: Vorlesen nimmt den gerenderten Clip, auch wenn die Aufgabe keine Clip-Adresse mitbringt.
import { afterEach, expect, it, vi } from "vitest";
import { speak } from "@/services/learning";

const played: string[] = [];
const said: string[] = [];
function fakeAudioAndVoice() {
  played.length = 0; said.length = 0;
  vi.stubGlobal("Audio", class { playbackRate = 1; constructor(public src: string) { played.push(src); } play() { return Promise.resolve(); } pause() {} });
  vi.stubGlobal("SpeechSynthesisUtterance", class { rate = 1; lang = ""; constructor(public text: string) {} });
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), speak: (u: { text: string }) => said.push(u.text) });
}
function answer(url: string | null) {
  const f = vi.fn(async (_url: string) => new Response(JSON.stringify({ url }), { status: 200 }));
  vi.stubGlobal("fetch", f);
  return f;
}
afterEach(() => vi.unstubAllGlobals());

it("ohne Clip-Adresse fragt es den Server nach dem Clip und spielt ihn", async () => {
  fakeAudioAndVoice();
  const f = answer("/audio/ab/x.opus");
  await speak("la carta (Brief)");
  expect(String(f.mock.calls[0][0])).toBe("/api/content/audio?text=la%20carta%20(Brief)");
  expect(played).toEqual(["/audio/ab/x.opus"]);
  expect(said).toEqual([]);
});

it("gibt es keinen Clip, liest der Browser vor", async () => {
  fakeAudioAndVoice();
  answer(null);
  await speak("Hola, ¿qué tal?");
  expect(played).toEqual([]);
  expect(said).toEqual(["Hola, ¿qué tal?"]);
});

it("mit Clip-Adresse keine Nachfrage beim Server", async () => {
  fakeAudioAndVoice();
  const f = answer(null);
  await speak("hola", "/audio/cd/y.opus");
  expect(f).not.toHaveBeenCalled();
  expect(played).toEqual(["/audio/cd/y.opus"]);
});

// ---------- Browserstimme: gezielt Spanisch, nicht die deutsche Standardstimme ----------
import { spanishVoice } from "@/services/learning";

const voice = (name: string, lang: string) => ({ name, lang }) as SpeechSynthesisVoice;

it("wählt eine spanische Stimme, Spanien zuerst", () => {
  const de = voice("Hedda", "de-DE"), mx = voice("Sabina", "es-MX"), es = voice("Helena", "es-ES");
  expect(spanishVoice([de, mx, es])).toBe(es);
  expect(spanishVoice([de, mx])).toBe(mx);
  expect(spanishVoice([de])).toBeNull();
  expect(spanishVoice([voice("Google español", "es_ES")])?.name).toBe("Google español");
});

it("die Browserstimme bekommt die spanische Stimme", async () => {
  const es = voice("Helena", "es-ES");
  const utts: { voice?: SpeechSynthesisVoice }[] = [];
  vi.stubGlobal("SpeechSynthesisUtterance", class { rate = 1; lang = ""; voice?: SpeechSynthesisVoice; constructor(public text: string) {} });
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), getVoices: () => [voice("Hedda", "de-DE"), es], speak: (u: never) => utts.push(u) });
  answer(null);
  await speak("¿Dónde está la estación?");
  expect(utts[0].voice).toBe(es);
});

// Changes after CR 13: „spricht gerade“ zuverlässig erkennen (Grundlage fürs Weiterschalten nach Rollenspielen)
import { whenQuiet } from "@/services/learning";

it("whenQuiet wartet, bis der Clip zu Ende ist, und auch über die Lücke zwischen zwei Sätzen", async () => {
  const clips: { onended: (() => void) | null }[] = [];
  vi.stubGlobal("Audio", class { playbackRate = 1; onended: (() => void) | null = null; onerror = null;
    constructor() { clips.push(this); } play() { return Promise.resolve(); } pause() {} });
  answer("/audio/a.opus");
  let quiet = false;
  const first = speak("Uno.", "/audio/a.opus", true);
  whenQuiet(100).then(() => { quiet = true; });
  await new Promise(r => setTimeout(r, 200));
  expect(quiet).toBe(false);                 // Clip läuft noch
  clips[0].onended?.(); await first;
  const second = speak("Dos.", "/audio/b.opus", true);  // gleich der nächste Satz
  await new Promise(r => setTimeout(r, 200));
  expect(quiet).toBe(false);
  clips[1].onended?.(); await second;
  await new Promise(r => setTimeout(r, 250));
  expect(quiet).toBe(true);
});

// ---------- Changes after CR 15: Browserstimme nur, wenn es wirklich keinen Clip gibt ----------
class FakeClip {
  static all: FakeClip[] = [];
  static plays: (() => Promise<void>)[] = [];   // Antwort je play()-Aufruf, danach klappt es
  playbackRate = 1; paused = false; calls = 0;
  onended: (() => void) | null = null; onerror: (() => void) | null = null;
  private abort: ((e: Error) => void) | null = null;
  constructor(public src: string) { FakeClip.all.push(this); }
  play() {
    this.calls++;
    const next = FakeClip.plays.shift();
    if (next) return Promise.race([next(), new Promise<void>((_, no) => { this.abort = no; })]);
    return Promise.resolve();
  }
  pause() { this.paused = true; this.abort?.(new DOMException("pause", "AbortError")); }
}
function clipsAndVoice(...plays: (() => Promise<void>)[]) {
  fakeAudioAndVoice();
  FakeClip.all = []; FakeClip.plays = plays;
  vi.stubGlobal("Audio", FakeClip);
}
const tick = (ms = 0) => new Promise(r => setTimeout(r, ms));

it("neu geladene Seite darf noch nicht abspielen: Clip wartet auf den ersten Klick, keine Browserstimme", async () => {
  clipsAndVoice(() => Promise.reject(new DOMException("erst klicken", "NotAllowedError")));
  await speak("Hola.", "/audio/a.opus");
  expect(said).toEqual([]);
  expect(FakeClip.all[0].calls).toBe(1);
  window.dispatchEvent(new Event("pointerdown")); await tick();
  expect(FakeClip.all[0].calls).toBe(2);
  window.dispatchEvent(new Event("pointerdown")); await tick();
  expect(FakeClip.all[0].calls).toBe(2);        // nur einmal nachholen
  expect(said).toEqual([]);
});

it("wartender Clip verfällt, wenn inzwischen etwas anderes gesprochen wird", async () => {
  clipsAndVoice(() => Promise.reject(new DOMException("erst klicken", "NotAllowedError")));
  await speak("Uno.", "/audio/a.opus");
  await speak("Dos.", "/audio/b.opus");
  window.dispatchEvent(new Event("keydown")); await tick();
  expect(FakeClip.all.map(c => c.calls)).toEqual([1, 1]);
});

it("Doppelklick auf Vorlesen: der abgebrochene Clip löst keine Browserstimme aus", async () => {
  clipsAndVoice(() => new Promise<void>(() => {}));    // lädt noch
  const first = speak("Hola.", "/audio/a.opus");
  await tick();
  await speak("Hola.", "/audio/a.opus");
  await first;
  expect(FakeClip.all[0].paused).toBe(true);
  expect(said).toEqual([]);
});

it("kaputte Clip-Datei: weiter die Browserstimme", async () => {
  clipsAndVoice(() => Promise.reject(new DOMException("404", "NotSupportedError")));
  await speak("Hola.", "/audio/weg.opus");
  expect(said).toEqual(["Hola."]);
});

it("„kein Clip da“ wird nicht gemerkt: nach dem Rendern kommt der Clip ohne Neuladen", async () => {
  fakeAudioAndVoice();
  answer(null);
  await speak("Recién hecho.");
  answer("/audio/ab/neu.opus");
  await speak("Recién hecho.");
  expect(said).toEqual(["Recién hecho."]);
  expect(played).toEqual(["/audio/ab/neu.opus"]);
});

it("Handy: beim Aufsetzen des Fingers noch gesperrt, beim Loslassen kommt der Clip", async () => {
  const locked = () => Promise.reject(new DOMException("erst klicken", "NotAllowedError"));
  clipsAndVoice(locked, locked);     // Laden und pointerdown scheitern, pointerup klappt (so verhält sich Chrome bei Touch)
  await speak("Hola.", "/audio/a.opus");
  window.dispatchEvent(new Event("pointerdown")); await tick();
  window.dispatchEvent(new Event("pointerup")); await tick();
  expect(FakeClip.all[0].calls).toBe(3);
  window.dispatchEvent(new Event("click")); await tick();
  expect(FakeClip.all[0].calls).toBe(3);        // läuft, also nicht nochmal
  expect(said).toEqual([]);
});
