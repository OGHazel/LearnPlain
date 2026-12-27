// Aufgabe 13: spanische Texte automatisch vorlesen, Wörter antippen (Übersetzung + Aussprache).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { autoText } from "@/controllers/learn/autoplay";
import { autoplay, saveAutoplay } from "@/services/tempo";
import EsText from "@/views/layout/EsText";

beforeEach(() => localStorage.clear());
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const task = (type: string, item: Record<string, unknown>) => ({ ch: "practice", type, item }) as never;

// ---------- Was wird beim Erscheinen vorgelesen? ----------

it("liest spanische Aufgaben beim Erscheinen vor", () => {
  expect(autoText(task("vmc", { es: "la mesa (Tisch)" }))).toBe("la mesa");
  expect(autoText(task("vflip", { es: "el libro" }))).toBe("el libro");
  expect(autoText(task("parrot", { es: "Hola, ¿qué tal?" }))).toBe("Hola, ¿qué tal?");
  expect(autoText(task("dict", { es: "Vivo en Valencia." }))).toBe("Vivo en Valencia.");
  expect(autoText(task("vsyn", { es: "contento" }))).toBe("contento");
  expect(autoText(task("pair", { say: "pero" }))).toBe("pero");
});

it("verrät keine Lösung: Lücken und deutsche Aufgaben bleiben stumm", () => {
  expect(autoText(task("choice", { s: "Me ___ Jonas." }))).toBeNull();
  expect(autoText(task("type", { s: "(yo) ___ en Valencia." }))).toBeNull();
  expect(autoText(task("vtype", { de: ["Tisch"] }))).toBeNull();
  expect(autoText(task("order", { de: "Ich wohne in Hamburg." }))).toBeNull();
  expect(autoText(task("theory", {}))).toBeNull();
  expect(autoText(task("read", { text: "Hola." }))).toBeNull();  // Lesetexte nur per ▶
});

it("Automatisch vorlesen ist an und lässt sich ausschalten", () => {
  expect(autoplay()).toBe(true);
  saveAutoplay(false);
  expect(autoplay()).toBe(false);
});

// ---------- Wort antippen ----------

function lookupAnswers(entries: { es: string; de: string[] }[], audio: string | null = null) {
  const f = vi.fn(async (_url: string) => new Response(JSON.stringify({ form: "hermana", audio, entries })));
  vi.stubGlobal("fetch", f);
  return f;
}

it("Antippen zeigt Grundform und Bedeutung und spricht das Wort", async () => {
  const f = lookupAnswers([{ es: "el hermano", de: ["der Bruder", "die Schwester"] }]);
  const speak = vi.fn();
  render(<EsText text="Mi hermana vive en Sevilla." speak={speak} />);
  fireEvent.click(screen.getByRole("button", { name: "hermana" }));
  expect(await screen.findByText("der Bruder, die Schwester")).toBeTruthy();
  expect(screen.getByText("el hermano")).toBeTruthy();
  expect(String(f.mock.calls[0][0])).toBe("/api/content/lookup?form=hermana");
  expect(speak).toHaveBeenCalledWith("hermana", null);
});

it("ohne Eintrag: Hinweis statt Übersetzung", async () => {
  lookupAnswers([]);
  render(<EsText text="Hola Ruzafa" speak={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Ruzafa" }));
  expect(await screen.findByText("Keine Übersetzung gefunden")).toBeTruthy();
});

it("gesperrt (Lösung wäre die Übersetzung): Wörter sind kein Knopf", () => {
  const f = lookupAnswers([]);
  render(<EsText text="la mesa" speak={vi.fn()} tap={false} />);
  expect(screen.queryByRole("button", { name: "mesa" })).toBeNull();
  expect(screen.getByText(/la mesa/)).toBeTruthy();
  expect(f).not.toHaveBeenCalled();
});

it("Kopfzeile: Automatisch vorlesen lässt sich ein- und ausschalten", async () => {
  const { default: TempoSwitch } = await import("@/views/layout/TempoSwitch");
  render(<TempoSwitch />);
  const auto = screen.getByRole("button", { name: "Automatisch vorlesen" });
  expect(auto.getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(auto);
  expect(autoplay()).toBe(false);
  expect(auto.getAttribute("aria-pressed")).toBe("false");
});

it("angetipptes Wort landet einmal im Vokabelheft (Aufgabe 14)", async () => {
  const f = vi.fn(async (url: string) => new Response(JSON.stringify(String(url).includes("/taps")
    ? { word: { id: "tener", es: "tener" }, new: true } : { form: "tuvieron", audio: null, entries: [{ es: "tener", de: ["haben"] }] })));
  vi.stubGlobal("fetch", f);
  render(<EsText text="Tuvieron prisa." speak={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Tuvieron" }));
  expect(await screen.findByText(/tener ist jetzt im Vokabelheft/)).toBeTruthy();
  const taps = () => f.mock.calls.filter(c => String(c[0]).includes("/taps")).length;
  expect(taps()).toBe(1);
  fireEvent.click(screen.getByRole("button", { name: "Tuvieron" }));   // zu
  fireEvent.click(screen.getByRole("button", { name: "Tuvieron" }));   // wieder auf
  await screen.findByText("haben");
  expect(taps()).toBe(1);
});
