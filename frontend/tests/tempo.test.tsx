// Vorlesetempo (Aufgabe 11): 1×, 🐢 0,85, 🐌 0,75 – pro Browser gemerkt, gilt für Clips und Browserstimme.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { play } from "@/services/audio";
import { speak } from "@/services/learning";
import { TEMPOS, saveTempo, tempo } from "@/services/tempo";
import TempoSwitch from "@/views/layout/TempoSwitch";

beforeEach(() => localStorage.clear());
afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

it("ohne Einstellung normales Tempo", () => {
  expect(tempo()).toBe(1);
});

it("merkt sich die gewählte Stufe", () => {
  saveTempo(0.85);
  expect(tempo()).toBe(0.85);
  saveTempo(0.75);
  expect(tempo()).toBe(0.75);
});

it("Unsinn im Speicher ergibt normales Tempo", () => {
  for (const v of ["abc", "0", "-1", "5", "0.5", ""]) {
    localStorage.setItem("lp.tempo", v);
    expect(tempo()).toBe(1);
  }
});

it("bietet genau die drei Stufen an", () => {
  expect(TEMPOS.map(t => t.rate)).toEqual([1, 0.85, 0.75]);
});

// Schritt 2: Wiedergabe im gewählten Tempo

function fakeAudio() {
  const made: { playbackRate: number }[] = [];
  vi.stubGlobal("Audio", class { playbackRate = 1; constructor() { made.push(this); } play() { return Promise.resolve(); } pause() {} });
  return made;
}
function fakeVoice() {
  const said: { rate: number }[] = [];
  vi.stubGlobal("SpeechSynthesisUtterance", class { rate = 1; lang = ""; constructor(public text: string) {} });
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), speak: (u: { rate: number }) => said.push(u) });
  return said;
}

it("Clips laufen im gewählten Tempo", async () => {
  const made = fakeAudio();
  saveTempo(0.75);
  play("/audio/x.opus");
  await speak("hola", "/audio/y.opus");
  expect(made.map(a => a.playbackRate)).toEqual([0.75, 0.75]);
});

it("Browserstimme: Grundtempo 0,9 mal gewählte Stufe", async () => {
  const said = fakeVoice();
  vi.stubGlobal("fetch", async () => new Response(JSON.stringify({ url: null })));  // kein Clip vorhanden
  await speak("hola");
  saveTempo(0.85);
  await speak("hola");
  expect(said.map(u => u.rate)).toEqual([0.9, 0.9 * 0.85]);
});

// Schritt 3: Umschalter in der Kopfzeile

it("Umschalter zeigt die gewählte Stufe und merkt sie sich", async () => {
  render(<TempoSwitch />);
  expect(screen.getByRole("button", { name: "Normales Tempo" }).getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Sehr langsam (0,75)" }));
  expect(tempo()).toBe(0.75);
  cleanup();
  render(<TempoSwitch />);
  expect((await screen.findByRole("button", { name: "Sehr langsam (0,75)" })).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByRole("button", { name: "Normales Tempo" }).getAttribute("aria-pressed")).toBe("false");
});
