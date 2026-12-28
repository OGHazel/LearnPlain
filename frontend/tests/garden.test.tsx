// Wortgarten: echte Zahl der empfohlenen Wörter im Wörterbuch, kurze Tagessitzung, ehrliche Erklärung
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import GardenCard from "@/views/vocab/GardenCard";
import TodayView from "@/views/today/TodayView";
import VocabView from "@/views/vocab/VocabView";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const garden = { stages: [30, 5, 3, 2], total: 40, due: 38, daily: 12, round: 20, per_day: 17 };

it("zeigt die echte Zahl, den Bestand und was die Tagessitzung davon nimmt", () => {
  render(<GardenCard g={garden} />);
  expect(screen.getByText("38 Wörter")).toBeTruthy();
  expect(screen.getByText(/höchstens 12/)).toBeTruthy();
  expect(screen.getByText("30")).toBeTruthy();
  const go = screen.getByRole("link", { name: /20 Wörter üben/ });
  expect(go.getAttribute("href")).toBe("/lernen?art=words");
});

it("erklärt, dass mehr Wörter mehr Wiederholungen heißen", () => {
  render(<GardenCard g={garden} />);
  expect(screen.getByText(/Mehr Wörter heißt auch mehr Wiederholungen/)).toBeTruthy();
  expect(screen.getByText(/rund 17 Wiederholungen am Tag/)).toBeTruthy();
});

it("kleine Runde nennt die kleine Zahl, ein Wort steht in der Einzahl", () => {
  render(<GardenCard g={{ ...garden, due: 1 }} />);
  expect(screen.getByRole("link", { name: /1 Wort üben/ })).toBeTruthy();
});

it("alles gegossen: kein Übungsknopf", () => {
  render(<GardenCard g={{ ...garden, due: 0 }} />);
  expect(screen.getByText(/Alles gegossen/)).toBeTruthy();
  expect(screen.queryByRole("link")).toBeNull();
});

it("leerer Garten zeigt nichts", () => {
  const { container } = render(<GardenCard g={{ ...garden, total: 0, due: 0 }} />);
  expect(container.innerHTML).toBe("");
});

const today = (more: number, done = false) => vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
  needs_placement: false, day_no: 3, done, due_tomorrow: 12, scenario: null, free: { forms: 0, decks: 0 }, week: { goal: 5, count: 0, days: [] },
  plan: { kind: "lesson", label: "Neu", due: 14, due_words: 12, more_words: more, new_words: 5, chapters: ["warm"], lesson: null },
}))));

it("Heute verweist auf die übrigen Wörter im Wörterbuch", async () => {
  today(26);
  render(<TodayView />);
  const link = await screen.findByRole("link", { name: /26 weitere Wörter/ });
  expect(link.getAttribute("href")).toBe("/woerter");
});

it("ohne übrige Wörter kein Hinweis", async () => {
  today(0);
  render(<TodayView />);
  await screen.findByText(/14 Wiederholungen/);
  expect(screen.queryByText(/weitere/)).toBeNull();
});

// Regression (Review): Fehler beim Wortgarten oder der Wortkarte blendete die ganze Liste aus, „Nochmal“ tat nichts
const mesa = { id: "mesa", es: "la mesa", de: ["Tisch"], wt: "N", emoji: "🪑", recognize: null, produce: null };
function vocabServer(broken: Set<string>) {
  const f = vi.fn(async (u: string) => {
    await new Promise(r => setTimeout(r, 20));
    const what = u.includes("garden") ? "garden" : u.includes("vocab/") ? "card" : "list";
    if (broken.has(what)) return new Response(JSON.stringify({ detail: `${what} kaputt` }), { status: 500 });
    return new Response(JSON.stringify(what === "garden" ? garden : [mesa]));
  });
  vi.stubGlobal("fetch", f);
}

it("Wortgarten lädt nicht: Liste bleibt, Nochmal lädt den Garten neu", async () => {
  const broken = new Set(["garden"]);
  vocabServer(broken);
  render(<VocabView />);
  expect(await screen.findByText("garden kaputt")).toBeTruthy();
  expect(await screen.findByText("Tisch")).toBeTruthy();
  broken.clear();
  fireEvent.click(screen.getByRole("button", { name: "Nochmal versuchen" }));
  expect(await screen.findByText("Dein Wortgarten")).toBeTruthy();
  expect(screen.queryByText("garden kaputt")).toBeNull();
});

it("Wortkarte lädt nicht: Meldung, Liste bleibt", async () => {
  vocabServer(new Set(["card"]));
  render(<VocabView />);
  fireEvent.click(await screen.findByRole("button", { name: /la mesa: Wortkarte/ }));
  expect(await screen.findByText("card kaputt")).toBeTruthy();
  expect(screen.getByText("Tisch")).toBeTruthy();
});

it("Liste lädt nicht: Nochmal fragt wirklich neu", async () => {
  const broken = new Set(["list"]);
  vocabServer(broken);
  render(<VocabView />);
  await screen.findByText("list kaputt");
  broken.clear();
  fireEvent.click(screen.getByRole("button", { name: "Nochmal versuchen" }));
  expect(await screen.findByText("Tisch")).toBeTruthy();
});
