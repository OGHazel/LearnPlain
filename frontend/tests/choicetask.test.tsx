// Auswahl mit „Warum?“: Nach Neuladen in der Begründungsphase geht es dort weiter (Regression Aufgabe 5).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ChoiceTask from "@/views/learn/ChoiceTask";

afterEach(cleanup);
const ITEM = { s: "La sopa ___ fría.", o: ["es", "está"], r: ["Zustand", "Eigenschaft"], code: "SE" };

it("nach Neuladen: Form gesperrt, Begründung wählbar und wird als r geschickt", async () => {
  const send = vi.fn(async () => null);
  render(<ChoiceTask kind="choice" item={{ ...ITEM, phase: "r" }} last={null} busy={false} send={send} cont={vi.fn()} speak={vi.fn()} />);
  expect(screen.getByText("Warum?")).toBeTruthy();
  expect((screen.getByRole("button", { name: "está" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Zustand" }));
  await waitFor(() => expect(send).toHaveBeenCalledWith({ r: 0 }));
});

it("frisch: erst die Form, keine Begründung sichtbar", () => {
  render(<ChoiceTask kind="choice" item={ITEM} last={null} busy={false} send={vi.fn()} cont={vi.fn()} speak={vi.fn()} />);
  expect(screen.queryByText("Warum?")).toBeNull();
  expect((screen.getByRole("button", { name: "está" }) as HTMLButtonElement).disabled).toBe(false);
});
