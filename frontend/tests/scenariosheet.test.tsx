// Szenario-Bogen (Review Aufgabe 9): Wer ein Szenario vor „Lesen“ geschafft hat, bekommt die neue
// Einheit angeboten, statt dass „Nochmal spielen“ beim Lesen landet und Lesen als erledigt gilt.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ScenarioSheet from "@/views/map/ScenarioSheet";

afterEach(cleanup);
const UNITS = ["Wörter", "Sprachmittel", "Rollenspiel", "Generalprobe – ohne Hilfen", "Lesen"];
const base = {
  id: "A1-K1-S2", title: "Im Café bestellen", emoji: "☕", level: "A1", cluster: "A1-K1", can: "Ich kann bestellen.",
  units: UNITS, words: { ok: 10, prac: 0, miss: 0, total: 10, key_miss: 0 }, missing: [], missing_more: [],
};
const item = (text: string) => screen.getAllByRole("listitem").find(li => li.textContent!.includes(text))!;

it("geschafft vor der neuen Einheit: Lesen offen und als nächste Einheit angeboten", () => {
  render(<ScenarioSheet s={{ ...base, unit: 4, done: true }} close={vi.fn()} />);
  expect(item("Generalprobe").textContent).toContain("✅");
  expect(item("Lesen").textContent).toContain("▶️");
  expect(screen.getByRole("link", { name: /Weiter: Lesen/ })).toBeTruthy();
  expect(screen.queryByText(/Nochmal spielen/)).toBeNull();
});

it("ganz geschafft: alles abgehakt, Nochmal spielen", () => {
  render(<ScenarioSheet s={{ ...base, unit: 5, done: true }} close={vi.fn()} />);
  expect(item("Lesen").textContent).toContain("✅");
  expect(screen.getByRole("link", { name: /Nochmal spielen/ })).toBeTruthy();
});

it("angefangen: nächste Einheit", () => {
  render(<ScenarioSheet s={{ ...base, unit: 2, done: false }} close={vi.fn()} />);
  expect(screen.getByRole("link", { name: /Einheit 3: Rollenspiel/ })).toBeTruthy();
});

it("zählt ehrlich und trennt wichtige von weiteren Wörtern (Aufgabe 14)", () => {
  const m = (id: string) => ({ id, es: id, de: "Bedeutung" });
  render(<ScenarioSheet s={{ ...base, unit: 0, done: false, words: { ok: 20, prac: 4, miss: 23, total: 47, key_miss: 1 },
    missing: [m("la cuenta")], missing_more: [m("la caña"), m("el cruasán")] }} close={vi.fn()} />);
  expect(screen.getByText("24 von 47")).toBeTruthy();
  expect(screen.getByText(/23 fehlen, davon 1 wichtige/)).toBeTruthy();
  expect(screen.getByText(/2 weitere Wörter/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Erst Wörter üben/ })).toBeTruthy();
});

it("fehlen nur weitere Wörter, geht es direkt los", () => {
  render(<ScenarioSheet s={{ ...base, unit: 0, done: false, words: { ok: 40, prac: 0, miss: 7, total: 47, key_miss: 0 } }} close={vi.fn()} />);
  expect(screen.queryByRole("link", { name: /Erst Wörter üben/ })).toBeNull();
});
