// Wortgarten: echte Zahl der empfohlenen Wörter im Wörterbuch, kurze Tagessitzung, ehrliche Erklärung
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import GardenCard from "@/views/vocab/GardenCard";
import TodayView from "@/views/today/TodayView";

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
  needs_placement: false, day_no: 3, done, due_tomorrow: 12, scenario: null, week: { goal: 5, count: 0, days: [] },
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
