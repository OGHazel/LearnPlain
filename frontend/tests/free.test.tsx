// Frei lernen (Aufgabe 19): Entdecken, Formen-Trainer, Lernstapel
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import DecksView from "@/views/vocab/DecksView";
import DiscoverView from "@/views/vocab/DiscoverView";
import FormsView from "@/views/vocab/FormsView";
import LearnView from "@/views/learn/LearnView";
import TodayView from "@/views/today/TodayView";

type Call = { url: string; body?: any };
let calls: Call[];
/** Antworten je Adresse; eine Funktion bekommt den Aufruf. Unbekanntes ergibt 404. */
function server(routes: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const call = { url: String(url), body: typeof init?.body === "string" ? JSON.parse(init.body) : undefined };
    calls.push(call);
    const key = Object.keys(routes).filter(k => call.url.includes(k)).sort((a, b) => b.length - a.length)[0];
    if (!key) return new Response(JSON.stringify({ detail: "Nicht gefunden." }), { status: 404 });
    const r = routes[key];
    return new Response(JSON.stringify(typeof r === "function" ? r(call) : r));
  }));
}
beforeEach(() => { calls = []; });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

// ---------- Entdecken ----------
const word = (id: string, known = false) => ({ id, es: id, de: [`${id}-de`], wt: "N", emoji: "", cluster: "A1-K1",
  recognize: known ? { interval: 1, reps: 1, due: "" } : null, produce: null });
const clusters = [{ id: "A1-K1", level: "A1", title: "Kennenlernen" }, { id: "B1-K1", level: "B1", title: "Reisen" }];
const many = Array.from({ length: 25 }, (_, k) => word(`w${k}`));

it("Entdecken: aussuchen, Kosten sehen, merken", async () => {
  server({ "/learning/discover": { total: 3, page: 50, items: [word("casa"), word("perro"), word("mesa", true)] }, "/content/clusters": clusters,
    "/learning/vocab": { added: 2, known: 0 } });
  render(<DiscoverView />);
  fireEvent.click(await screen.findByRole("checkbox", { name: /casa/ }));
  expect(screen.getByText(/1 neues Wort kostet anfangs rund 1 Wiederholung am Tag/)).toBeTruthy();
  fireEvent.click(screen.getByRole("checkbox", { name: /perro/ }));
  expect(screen.getByText(/2 neue Wörter kosten anfangs rund 2 Wiederholungen am Tag/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /Merken/ }));
  expect(await screen.findByText(/2 Wörter gemerkt/)).toBeTruthy();
  expect(calls.find(c => c.url.includes("/learning/vocab"))?.body).toEqual({ words: ["casa", "perro"] });
  expect(screen.queryByRole("button", { name: /Merken/ })).toBeNull();   // Auswahl ist leer
  expect((screen.getByRole("checkbox", { name: /mesa/ }) as HTMLInputElement).disabled).toBe(true);   // schon im Heft
});

it("Entdecken: höchstens 20 auf einmal", async () => {
  server({ "/learning/discover": { total: 25, page: 50, items: many }, "/content/clusters": clusters });
  render(<DiscoverView />);
  await screen.findByRole("checkbox", { name: /w0-de/ });
  for (const b of screen.getAllByRole("checkbox", { name: /-de/ })) fireEvent.click(b);
  expect(screen.getByText(/20 ausgewählt/)).toBeTruthy();
  expect(screen.getByText(/Mehr als 20 auf einmal/)).toBeTruthy();
});

it("Entdecken: Niveau filtert Themen und Wörter, mehr laden hängt an", async () => {
  server({ "/content/clusters": clusters, "/learning/discover": (c: Call) => c.url.includes("offset=1")
    ? { total: 2, page: 1, items: [word("ultimo")] } : { total: 2, page: 1, items: [word("casa")] } });
  render(<DiscoverView />);
  fireEvent.click(await screen.findByRole("button", { name: "B1" }));
  await waitFor(() => expect(calls.some(c => c.url.includes("level=B1"))).toBe(true));
  expect(screen.queryByRole("option", { name: /Kennenlernen/ })).toBeNull();
  expect(screen.getByRole("option", { name: /Reisen/ })).toBeTruthy();
  fireEvent.click(await screen.findByRole("button", { name: /Mehr laden/ }));
  expect(await screen.findByRole("checkbox", { name: /ultimo/ })).toBeTruthy();
  expect(screen.getByRole("checkbox", { name: /casa/ })).toBeTruthy();
});

it("Entdecken: nichts gefunden", async () => {
  server({ "/learning/discover": { total: 0, page: 50, items: [] }, "/content/clusters": clusters });
  render(<DiscoverView />);
  expect(await screen.findByText(/Nichts gefunden/)).toBeTruthy();
});

// ---------- Formen ----------
const tense = { key: "indef", title: "Indefinido", group: "Vergangenheit", use: "abgeschlossen", stages: [2, 0, 1, 0], due: 1 };

it("Formen: Zeit wählen, eigene oder alle Verben, Fälliges zuerst", async () => {
  server({ "/learning/forms": { tenses: [tense], own: 7, verbs: 900, due: 3 } });
  render(<FormsView />);
  expect((await screen.findByRole("link", { name: /3 fällige/ })).getAttribute("href")).toBe("/lernen?art=forms");
  expect(screen.getByRole("link", { name: /Indefinido/ }).getAttribute("href")).toBe("/lernen?art=forms&code=indef&verben=mine");
  fireEvent.click(screen.getByRole("button", { name: /Alle Verben/ }));
  expect(screen.getByRole("link", { name: /Indefinido/ }).getAttribute("href")).toBe("/lernen?art=forms&code=indef&verben=all");
});

it("Formen: ohne eigene Verben gleich alle", async () => {
  server({ "/learning/forms": { tenses: [tense], own: 0, verbs: 900, due: 0 } });
  render(<FormsView />);
  expect((await screen.findByRole("link", { name: /Indefinido/ })).getAttribute("href")).toContain("verben=all");
  expect((screen.getByRole("button", { name: /Meine Verben/ }) as HTMLButtonElement).disabled).toBe(true);
});

// ---------- Stapel ----------
const deck = { id: "bio", title: "Biologie", license: "CC0-1.0", authors: ["Ana"], total: 9, new: 4, due: 2, stages: [3, 2, 0, 0] };

it("Stapel: Fälliges und Neues, fertige ohne Knopf", async () => {
  server({ "/learning/decks": { decks: [deck, { ...deck, id: "x", title: "Fertig", new: 0, due: 0 }], problems: [] } });
  render(<DecksView />);
  const go = await screen.findByRole("link", { name: /Biologie/ });
  expect(go.getAttribute("href")).toBe("/lernen?art=deck&stapel=bio");
  expect(screen.getByText(/2 fällig · 4 neu/)).toBeTruthy();
  expect(screen.queryByRole("link", { name: /Fertig/ })).toBeNull();
});

it("Stapel: leer erklärt den Weg, Admin sieht übersprungene Pakete", async () => {
  server({ "/learning/decks": { decks: [], problems: ["Paket „bio“, karten.toml: Datei fehlt"] } });
  render(<DecksView />);
  expect(await screen.findByText(/Noch keine Stapel/)).toBeTruthy();
  expect(screen.getByText(/karten.toml: Datei fehlt/)).toBeTruthy();
});

// ---------- Lernen ----------
const session = (tasks: any[], more = {}) => ({ id: 1, kind: "deck", pos: 0, scenario: null, finished: false, lesson: null,
  chapters: ["practice"], tasks, deck: { id: "bio", title: "Biologie" }, ...more });
const done = { pct: 100, new_cards: 0, can: null, consolidate: false, due_tomorrow: 0, check: null, top_error: null, left: 0 };

it("Frage und Antwort: aufdecken, einschätzen, Ergebnis", async () => {
  server({ "/learning/sessions": session([{ ch: "practice", type: "qa", item: { q: "Wie viele Kammern?" } }]),
    "/learning/sessions/1/answers": (c: Call) => c.body.answer.show
      ? { ok: null, done: false, feedback: { exact: "Vier", why: "Zwei und zwei.", note: "Quelle: S. 12" }, next: 0, inserted: 0, finished: false, result: null }
      : { ok: true, done: true, feedback: { exact: "Vier", plain: true }, next: 1, inserted: 0, finished: true, result: done } });
  render(<LearnView art="deck" stapel="bio" />);
  expect(await screen.findByText("Wie viele Kammern?")).toBeTruthy();
  expect(calls.find(c => c.url.endsWith("/sessions"))?.body).toMatchObject({ kind: "deck", deck: "bio" });
  expect(screen.queryByText("Vier")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Antwort zeigen/ }));
  expect(await screen.findByText("Vier")).toBeTruthy();
  expect(screen.getByText("Quelle: S. 12")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /Wusste ich$/ }));
  expect(await screen.findByText(/Alles gegossen/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Zu den Stapeln/ }).getAttribute("href")).toBe("/woerter/stapel");
});

it("nach Neuladen bleibt die Antwort aufgedeckt", async () => {
  server({ "/learning/sessions": session([{ ch: "practice", type: "qa", item: { q: "Frage", exact: "Vier", why: "", note: "Quelle: S. 12" } }]) });
  render(<LearnView art="deck" stapel="bio" />);
  expect(await screen.findByText("Vier")).toBeTruthy();
  expect(screen.getByRole("button", { name: /Wusste ich nicht/ })).toBeTruthy();
});

it("Lückentext: letzte Erklärung bleibt stehen, bis man weitergeht; kein Spanisch im Stapel", async () => {
  server({ "/learning/sessions": session([{ ch: "practice", type: "cloze", item: { q: "Die Arterie heißt ___." } }]),
    "/learning/sessions/1/answers": { ok: true, done: true, feedback: { exact: "Aorta", why: "Aus der linken Kammer.", note: "Quelle: S. 13", plain: true },
      next: 1, inserted: 0, finished: true, result: { ...done, left: 5 } } });
  render(<LearnView art="deck" stapel="bio" />);
  const input = await screen.findByLabelText("Deine Antwort");
  expect(screen.queryByLabelText("Sonderzeichen")).toBeNull();
  fireEvent.change(input, { target: { value: "Aorta" } });
  fireEvent.click(screen.getByRole("button", { name: /Prüfen/ }));
  expect(await screen.findByText("Aus der linken Kammer.")).toBeTruthy();
  expect(screen.getByText(/Richtig!/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Weiter" }));
  expect(await screen.findByText(/Runde geschafft/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Nächste Runde/ }).getAttribute("href")).toBe("/lernen?art=deck&stapel=bio");
});

it("Ergebnis im Stapel: neue Karten sind ein Angebot, kein Rückstand", async () => {
  const finish = (left: number) => server({ "/learning/sessions": session([{ ch: "practice", type: "qa", item: { q: "F", exact: "A", why: "", note: "" } }]),
    "/learning/sessions/1/answers": { ok: true, done: true, feedback: { plain: true }, next: 1, inserted: 0, finished: true, result: { ...done, left, new: 30 } } });
  finish(0);
  render(<LearnView art="deck" stapel="bio" />);
  fireEvent.click(await screen.findByRole("button", { name: /Wusste ich$/ }));
  expect(await screen.findByText(/Alles gegossen/)).toBeTruthy();
  expect(screen.queryByText(/noch dran/)).toBeNull();
  expect(screen.getByText(/30 neue Karten/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Neue Karten lernen/ }).getAttribute("href")).toBe("/lernen?art=deck&stapel=bio");
  cleanup();
  finish(6);
  render(<LearnView art="deck" stapel="bio" />);
  fireEvent.click(await screen.findByRole("button", { name: /Wusste ich$/ }));
  expect((await screen.findByText(/Heute noch dran/)).textContent).toBe("Heute noch dran: 6");
  expect(screen.getByRole("link", { name: /Nächste Runde/ })).toBeTruthy();
});

it("Verbform: zeigt Verb, Person und Zeit, liest nichts vor", async () => {
  const spoken = vi.fn();
  vi.stubGlobal("speechSynthesis", { speak: spoken, cancel: vi.fn(), getVoices: () => [] });
  server({ "/learning/sessions": session([{ ch: "practice", type: "form", item: { es: "tener", de: ["haben"], emoji: "", who: "yo", tense: "Indefinido", use: "abgeschlossen" } }],
    { kind: "forms", deck: null }) });
  render(<LearnView art="forms" code="indef" verben="all" />);
  expect(await screen.findByText(/tener/)).toBeTruthy();
  expect(screen.getByText("yo")).toBeTruthy();
  expect(screen.getByText(/Indefinido/)).toBeTruthy();
  expect(calls.find(c => c.url.endsWith("/sessions"))?.body).toMatchObject({ kind: "forms", code: "indef", scope: "all" });
  expect(spoken).not.toHaveBeenCalled();
});

it("Heute verweist auf fällige Formen und Karten", async () => {
  server({ "/learning/today": { needs_placement: false, day_no: 3, done: false, due_tomorrow: 0, scenario: null, week: { goal: 5, count: 0, days: [] },
    free: { forms: 4, decks: 1 }, plan: { kind: "lesson", label: "Neu", due: 0, due_words: 0, more_words: 0, new_words: 5, chapters: ["warm"], lesson: null } } });
  render(<TodayView />);
  expect((await screen.findByRole("link", { name: /4 Verbformen/ })).getAttribute("href")).toBe("/woerter/formen");
  expect(screen.getByRole("link", { name: /1 Karte/ }).getAttribute("href")).toBe("/woerter/stapel");
});
