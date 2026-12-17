// Lesen im Szenario (Aufgabe 9): Text, Glossar für unbekannte Wörter, Fragen ohne Lösung.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ReadTask } from "@/views/learn/SimpleTasks";

afterEach(cleanup);
const ITEM = {
  title: "Ficha de inscripción",
  text: "Nombre: Lucía\nEdad: 29 años",
  gloss: { apellidos: "Nachnamen", "ficha de inscripción": "Anmeldeformular" },
  q: [{ q: "¿Cuántos años tiene Lucía?", o: ["19", "29"] }],
};

function show(item: object) {
  const send = vi.fn(async () => null);
  render(<ReadTask item={item as Record<string, unknown>} last={null} busy={false} send={send} cont={vi.fn()} speak={vi.fn()} />);
  return send;
}

it("zeigt das Glossar mit Übersetzung", () => {
  show(ITEM);
  expect(screen.getByText("apellidos")).toBeTruthy();
  expect(screen.getByText("Nachnamen")).toBeTruthy();
});

it("ohne Glossar keine leere Wörterliste", () => {
  show({ ...ITEM, gloss: {} });
  expect(screen.queryByText("Wörter im Text")).toBeNull();
});

it("Antwort geht als Frage und Option an den Server", async () => {
  const send = show(ITEM);
  fireEvent.click(screen.getByRole("button", { name: "29" }));
  await waitFor(() => expect(send).toHaveBeenCalledWith({ q: 0, o: 1 }));
});
