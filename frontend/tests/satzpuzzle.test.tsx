// Satzpuzzle so, wie man es bedient: Kacheln legen und wieder herausnehmen, prüfen, weiter.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Attempt, PuzzleItem } from "@/models";
import SatzpuzzleView from "@/views/games/SatzpuzzleView";

vi.mock("@/services/audio", () => ({ play: vi.fn() }));
afterEach(cleanup);

const ITEMS: PuzzleItem[] = [
  { id: "p1", de: "Das Haus ist groß.", es: "La casa es grande.", tiles: ["grande", "la", "es", "casa", "pequeña"],
    solution: ["la", "casa", "es", "grande"], end: "." },
  { id: "p2", de: "Ich wohne in Berlin.", es: "Vivo en Berlín.", tiles: ["en", "Berlín", "vivo"],
    solution: ["vivo", "en", "Berlín"], end: "." },
];

function setup(items = ITEMS) {
  const onDone = vi.fn<(a: Attempt[]) => void>();
  const view = render(<SatzpuzzleView items={items} params={{}} tier={1} onDone={onDone} />);
  const [answer, pool] = Array.from(view.container.querySelectorAll<HTMLElement>(".tiles"));
  return { onDone, answer, pool };
}

// alle Kacheln mit diesem Text, auch die unsichtbaren Platzhalter (die fehlen im Barrierefreiheitsbaum)
const tilesNamed = (box: HTMLElement, text: string) =>
  Array.from(box.querySelectorAll<HTMLButtonElement>("button")).filter(b => b.textContent === text);
const poolTile = (pool: HTMLElement, text: string) => tilesNamed(pool, text).find(b => !b.disabled)!;
const lay = (pool: HTMLElement, words: string[]) => words.forEach(w => fireEvent.click(poolTile(pool, w)));
const laid = (answer: HTMLElement) => within(answer).queryAllByRole("button").map(b => b.textContent);

describe("Satzpuzzle", () => {
  it("legt Kacheln in die Antwort und sperrt sie im Vorrat", () => {
    const { answer, pool } = setup();
    lay(pool, ["la", "casa"]);
    expect(laid(answer)).toEqual(["la", "casa"]);
    // gelegte Kacheln bleiben im Vorrat als Platzhalter stehen: gesperrt und unsichtbar
    const [used] = tilesNamed(pool, "la");
    expect(used.disabled).toBe(true);
    expect(used.style.visibility).toBe("hidden");
  });

  it("nimmt eine Kachel aus der Mitte wieder heraus, der Rest bleibt in Reihenfolge", () => {
    const { answer, pool } = setup();
    lay(pool, ["la", "casa", "es"]);
    fireEvent.click(within(answer).getByRole("button", { name: "casa" }));
    expect(laid(answer)).toEqual(["la", "es"]);
    expect(tilesNamed(pool, "casa")[0].disabled).toBe(false);
    expect(tilesNamed(pool, "casa")[0].style.visibility).toBe("visible");
    lay(pool, ["casa"]);
    expect(laid(answer)).toEqual(["la", "es", "casa"]);
  });

  it("Prüfen geht erst, wenn mindestens eine Kachel liegt", () => {
    const { pool } = setup();
    expect((screen.getByRole("button", { name: "Prüfen" }) as HTMLButtonElement).disabled).toBe(true);
    lay(pool, ["la"]);
    expect((screen.getByRole("button", { name: "Prüfen" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("erfasst einen falschen Versuch mit Antwort und zeigt die Lösung", () => {
    const { onDone, answer, pool } = setup([ITEMS[0]]);
    lay(pool, ["la", "casa", "es", "pequeña"]);
    fireEvent.click(screen.getByRole("button", { name: "Prüfen" }));
    expect(screen.getByText("Richtig wäre:")).toBeTruthy();
    expect(screen.getByText("La casa es grande.")).toBeTruthy();
    // nach dem Prüfen ist nichts mehr verschiebbar
    expect(within(answer).getAllByRole("button").every(b => (b as HTMLButtonElement).disabled)).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Weiter" }));
    expect(onDone).toHaveBeenCalledTimes(1);
    const [attempt] = onDone.mock.calls[0][0];
    expect(attempt).toMatchObject({ item_id: "p1", correct: false, answer: "la casa es pequeña" });
    expect(attempt.ms).toBeGreaterThanOrEqual(0);
  });

  it("wertet Groß- und Kleinschreibung nicht als Fehler", () => {
    const { onDone, pool } = setup([ITEMS[1]]);
    lay(pool, ["vivo", "en", "Berlín"]);
    fireEvent.click(screen.getByRole("button", { name: "Prüfen" }));
    expect(screen.getByText("¡Correcto!")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Weiter" }));
    expect(onDone.mock.calls[0][0]).toEqual([expect.objectContaining({ item_id: "p2", correct: true })]);
  });

  it("schließt die Sitzung erst nach der letzten Aufgabe ab, mit allen Versuchen", () => {
    const { onDone, answer, pool } = setup();
    expect(screen.getByText("1 / 2")).toBeTruthy();
    lay(pool, ["la", "casa", "es", "grande"]);
    fireEvent.click(screen.getByRole("button", { name: "Prüfen" }));
    fireEvent.click(screen.getByRole("button", { name: "Weiter" }));
    expect(onDone).not.toHaveBeenCalled();
    expect(screen.getByText("2 / 2")).toBeTruthy();
    expect(laid(answer)).toEqual([]);   // neue Aufgabe beginnt leer
    lay(pool, ["en", "vivo", "Berlín"]);
    fireEvent.click(screen.getByRole("button", { name: "Prüfen" }));
    fireEvent.click(screen.getByRole("button", { name: "Weiter" }));
    expect(onDone).toHaveBeenCalledTimes(1);
    expect(onDone.mock.calls[0][0].map(a => [a.item_id, a.correct])).toEqual([["p1", true], ["p2", false]]);
  });

  it("schließt bei einem Doppelklick auf Weiter nur einmal ab", () => {
    const { onDone, pool } = setup([ITEMS[1]]);
    lay(pool, ["vivo", "en", "Berlín"]);
    fireEvent.click(screen.getByRole("button", { name: "Prüfen" }));
    const weiter = screen.getByRole("button", { name: "Weiter" });
    fireEvent.click(weiter);
    fireEvent.click(weiter);
    expect(onDone).toHaveBeenCalledTimes(1);
  });
});
