// Aufgabe 14: Wortkarte mit Formen nach Gruppen; Versionsanzeige
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import WordCard from "@/views/vocab/WordCard";
import VersionInfo from "@/views/layout/VersionInfo";
import { APP_VERSION } from "@/models/version";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const word = {
  id: "tener", es: "tener", de: ["haben"], wt: "V", emoji: "🤲", recognize: null, produce: null, audio: "/audio/t.opus",
  ex: ["Tengo un perro.", "Ich habe einen Hund."] as [string, string], mn: "", ff: "",
  sections: [
    { title: "Präsens", group: "Gegenwart", use: "jetzt", rows: [["yo", "tengo"]] as [string, string][] },
    { title: "Indefinido", group: "Vergangenheit", use: "", rows: [["yo", "tuve"]] as [string, string][] },
    { title: "Imperfecto", group: "Vergangenheit", use: "", rows: [["yo", "tenía"]] as [string, string][] },
  ],
};

it("zeigt erst die Gegenwart, dann auf Wunsch alle Vergangenheitsformen zusammen", () => {
  render(<WordCard w={word} speak={vi.fn()} close={vi.fn()} />);
  expect(screen.getByText("tengo")).toBeTruthy();
  expect(screen.queryByText("tuve")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Vergangenheit" }));
  expect(screen.getByText("tuve")).toBeTruthy();
  expect(screen.getByText("tenía")).toBeTruthy();
});

it("Vorlesen nutzt den gerenderten Clip, Escape schließt", () => {
  const speak = vi.fn(), close = vi.fn();
  render(<WordCard w={word} speak={speak} close={close} />);
  fireEvent.click(screen.getByRole("button", { name: "tener anhören" }));
  expect(speak).toHaveBeenCalledWith("tener", "/audio/t.opus");
  fireEvent.keyDown(window, { key: "Escape" });
  expect(close).toHaveBeenCalled();
});

it("Wörter ohne Formen sagen das", () => {
  render(<WordCard w={{ ...word, sections: [] }} speak={vi.fn()} close={vi.fn()} />);
  expect(screen.getByText(/ändert seine Form nicht/)).toBeTruthy();
});

const server = (body: object) => vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body))));

it("Version und Stand der Inhalte", async () => {
  server({ version: APP_VERSION, content: "2026-12-27T21:00:00+00:00" });
  render(<VersionInfo />);
  expect(await screen.findByText(/Inhalte vom 27\.12\.2026/)).toBeTruthy();
  expect(screen.queryByText(/neu bauen/)).toBeNull();
});

it("warnt, wenn Backend und Frontend verschieden alt sind", async () => {
  server({ version: "0.9.0", content: null });
  render(<VersionInfo />);
  expect(await screen.findByText(/Backend läuft mit Version 0\.9/)).toBeTruthy();
  expect(screen.getByText(/noch keine Inhalte/)).toBeTruthy();
});
