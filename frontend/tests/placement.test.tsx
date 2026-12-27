// Aufgabe 17: Einstufung Frage für Frage; der Server entscheidet, welche Frage als Nächstes kommt
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import StartView from "@/views/start/StartView";
import * as learning from "@/services/learning";

vi.mock("@/services/learning");
const next = vi.mocked(learning.placementNext), place = vi.mocked(learning.place);
const q = (id: string, lesson: number, number: number) =>
  ({ question: { id, s: `Frage ${id}`, o: ["ja", "nein"] }, lesson, lessons: 15, number, per_lesson: 3 });
const end = { question: null, lesson: 0, lessons: 0, number: 0, per_lesson: 0 };

beforeEach(() => { vi.resetAllMocks(); });

it("fragt nach jeder Antwort die nächste Frage ab und schickt am Ende alle Antworten", async () => {
  next.mockResolvedValueOnce(q("L01-1", 1, 1)).mockResolvedValueOnce(q("L03-1", 2, 1)).mockResolvedValueOnce(end);
  place.mockResolvedValue({ recognized: [], start: "L01" });
  render(<StartView />);
  fireEvent.click(screen.getByText("Los geht's"));
  await screen.findByText("Frage L01-1");
  expect(screen.getByText(/Lektion 1 von 15 · Frage 1 von 3/)).toBeTruthy();
  fireEvent.click(screen.getByText("🤷 Weiß ich nicht"));
  await screen.findByText("Frage L03-1");
  expect(next).toHaveBeenLastCalledWith("quick", { "L01-1": null });
  fireEvent.click(screen.getByText("nein"));
  await screen.findByText("Eingestuft!");
  expect(place).toHaveBeenCalledWith("quick", { "L01-1": null, "L03-1": 1 });
});

it("Verbindungsfehler: die Antwort bleibt erhalten und lässt sich nochmal senden", async () => {
  next.mockResolvedValueOnce(q("L01-1", 1, 1)).mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce(q("L01-2", 1, 2));
  render(<StartView />);
  fireEvent.click(screen.getByText("Los geht's"));
  await screen.findByText("Frage L01-1");
  fireEvent.click(screen.getByText("ja"));
  fireEvent.click(await screen.findByText("Nochmal senden"));
  await screen.findByText("Frage L01-2");
  expect(next).toHaveBeenLastCalledWith("quick", { "L01-1": 0 });
});

it("Wiederholung ohne offene Lektionen sagt das", async () => {
  next.mockResolvedValueOnce(end);
  render(<StartView mode="open" />);
  fireEvent.click(screen.getByText("Test starten"));
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("Keine offenen Fragen"));
  expect(place).not.toHaveBeenCalled();
});
