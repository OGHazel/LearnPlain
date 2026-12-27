// Fortschritt: Baustellen lassen sich abhaken, Spickzettel wachsen und lassen sich üben oder neu lernen
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import HomeView from "@/views/home/HomeView";
import LearnView from "@/views/learn/LearnView";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const view = {
  can: [], cheat: [], memory: { neu: 0, waechst: 0, sitzt: 0, fest: 0, total: 0 }, sound_sites: [],
  numbers: { days: 1, rate: 80, speed: null },
  sites: [{ code: "SE", label: "ser oder estar", count: 3, repairable: true }, { code: "PP", label: "por oder para", count: 2, repairable: false }],
  sites_done: [{ code: "GEN", label: "Genus und Artikel" }],
};
const server = (over: object) => vi.stubGlobal("fetch", vi.fn(async (u: string) => new Response(JSON.stringify(
  u.includes("overview") ? { ...view, ...over } : u.includes("summary") ? { due: 0, clusters: [] } : u.includes("version") ? { version: "1.0.1", content: null } : []))));

it("offene Baustelle reparieren, abgehakte mit Haken, ohne Stoff kein toter Knopf", async () => {
  server({});
  render(<HomeView />);
  expect(await screen.findByText(/ser oder estar/)).toBeTruthy();
  const links = screen.getAllByRole("link", { name: /Reparieren/ });
  expect(links.map(a => a.getAttribute("href"))).toEqual(["/lernen?art=repair&code=SE"]);
  expect(screen.getByText(/noch zu wenig Übungsstoff/)).toBeTruthy();
  expect(screen.getByText(/✅ Genus und Artikel/)).toBeTruthy();
});

const result = { pct: 90, new_cards: 0, can: null, consolidate: false, due_tomorrow: 0, check: null, top_error: null };
function finished(kind: string, extra: object) {
  vi.stubGlobal("fetch", vi.fn(async (u: string) => new Response(JSON.stringify(u.includes("/answers")
    ? { ok: true, done: true, finished: true, feedback: {}, result: { ...result, ...extra }, offer: null }
    : { id: 1, kind, pos: 0, scenario: null, repair: { code: "GEN", label: "Genus und Artikel" }, finished: false, lesson: { id: "L01", title: "Artikel", emoji: "" },
        chapters: ["practice"], tasks: [{ ch: "practice", type: "vflip", item: { id: "mesa", es: "la mesa", de: ["Tisch"], wt: "N", emoji: "" } }] }))));
}
async function play() {
  (await screen.findByRole("button", { name: /Bedeutung zeigen/ })).click();
  (await screen.findByRole("button", { name: /Wusste ich$/ })).click();
}

it("gelungene Reparatur sagt: abgehakt", async () => {
  finished("repair", { repair: { done: true, goal: 80 } });
  render(<LearnView art="repair" code="GEN" />);
  await play();
  expect(await screen.findByText(/Baustelle abgehakt/)).toBeTruthy();
  expect(screen.getByRole("link", { name: "Zum Fortschritt" }).getAttribute("href")).toBe("/fortschritt");
});

it("schwache Reparatur nennt das Ziel und bietet die nächste an", async () => {
  finished("repair", { pct: 60, repair: { done: false, goal: 80 } });
  render(<LearnView art="repair" code="GEN" />);
  await play();
  expect(await screen.findByText(/80 %/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Nochmal reparieren/ }).getAttribute("href")).toBe("/lernen?art=repair&code=GEN");
});
