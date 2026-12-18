// Rollenspiel als Chat: Schritte nacheinander, Rückmeldung bei falscher Auswahl, Tipp beim Tippen,
// Generalprobe ohne Hilfen, Abschluss erst nach dem letzten Schritt. Der Server wird simuliert.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AnswerResult } from "@/models";
import RoleTask from "@/views/learn/RoleTask";

vi.mock("@/controllers/useSpeaking", () => ({
  useRecorder: () => ({ state: "idle", error: "", dictate: vi.fn(), stop: vi.fn() }),
}));
afterEach(cleanup);
// Sätze des Gegenübers bestehen aus antippbaren Wörtern (Aufgabe 13): ganze Sprechblase durchsuchen
const bubble = (re: RegExp) => screen.queryAllByText((_, el) => !!el?.classList.contains("bubble") && re.test(el.textContent ?? ""));

const STEPS = [
  { who: "🧑‍🍳 Camarero", es: "¡Hola! ¿Qué quieres tomar?", de: "Hallo! Was möchtest du?" },
  { you: "choice", q: "Bestelle einen Milchkaffee.", o: ["Una café con leche.", "Un café con leche."] },
  { who: "🧑‍🍳 Camarero", es: "¿Algo más?", de: "Sonst noch etwas?" },
  { you: "type", q: "Bitte um die Rechnung.", hint: "la cuenta" },
];

const res = (over: Partial<AnswerResult>): AnswerResult =>
  ({ ok: true, done: false, feedback: {}, next: 0, inserted: 0, finished: false, result: null, ...over });

function setup(replies: AnswerResult[], props: { test?: boolean; at?: number } = {}) {
  const send = vi.fn(async () => replies.shift() ?? null);
  const cont = vi.fn();
  const view = render(<RoleTask kind="role" item={{ steps: STEPS, partner: "🧑‍🍳", title: "Im Café", at: props.at ?? 1 }}
    test={props.test} last={null} busy={false} send={send} cont={cont} speak={vi.fn()} way="none" />);
  return { send, cont, view };
}

describe("Rollenspiel", () => {
  it("zeigt bis zum ersten eigenen Schritt und schickt die Auswahl als Index", async () => {
    const { send } = setup([res({ ok: true, feedback: { step_done: true, next_step: 3, model: "Un café con leche." } })]);
    expect(bubble(/Qué quieres tomar/)).toHaveLength(1);
    expect(bubble(/Algo más/)).toHaveLength(0);          // spätere Sätze noch nicht sichtbar
    fireEvent.click(screen.getByRole("button", { name: "Un café con leche." }));
    await waitFor(() => expect(send).toHaveBeenCalledWith({ step: 1, o: 1 }));
    await waitFor(() => expect(bubble(/Algo más/)).toHaveLength(1));
    expect(screen.getByLabelText("Deine Antwort")).toBeTruthy();  // nächster Schritt: frei tippen
  });

  it("falsche Auswahl: Rückmeldung, Schritt bleibt offen", async () => {
    setup([res({ ok: false, feedback: { step_done: false, fb: "café ist maskulin → un café." } })]);
    fireEvent.click(screen.getByRole("button", { name: "Una café con leche." }));
    await screen.findByText("café ist maskulin → un café.");
    expect(screen.getByRole("button", { name: "Un café con leche." })).toBeTruthy();
  });

  it("zweimal daneben: Musterlösung, dann Abschluss mit eigenem Knopf", async () => {
    const { send, cont, view } = setup([
      res({ ok: false, feedback: { step_done: false, hint: "la cuenta" } }),
      res({ ok: false, done: true, feedback: { step_done: true, next_step: null, model: "La cuenta, por favor." } }),
    ], { at: 3 });
    const input = screen.getByLabelText("Deine Antwort");
    fireEvent.change(input, { target: { value: "no sé" } });
    fireEvent.click(screen.getByRole("button", { name: "Antworten" }));
    await screen.findByText(/schaut fragend/);
    fireEvent.change(input, { target: { value: "tampoco" } });
    fireEvent.click(screen.getByRole("button", { name: "Antworten" }));
    await screen.findByText("La cuenta, por favor.");
    expect(send).toHaveBeenLastCalledWith({ step: 3, text: "tampoco" });
    view.rerender(<RoleTask kind="role" item={{ steps: STEPS, partner: "🧑‍🍳", title: "Im Café", at: 3 }} last={res({ ok: false, done: true })}
      busy={false} send={send} cont={cont} speak={vi.fn()} way="none" />);
    fireEvent.click(await screen.findByRole("button", { name: "Rollenspiel abschließen" }));
    expect(cont).toHaveBeenCalledTimes(1);
  });

  it("Generalprobe: keine Auswahl, kein Tipp – auch Auswahlschritte werden frei getippt", () => {
    setup([], { test: true, at: 1 });
    expect(screen.queryByRole("button", { name: "Un café con leche." })).toBeNull();
    expect(screen.getByLabelText("Deine Antwort")).toBeTruthy();
    expect(screen.queryByText("💡 Tipp")).toBeNull();                 // aufklappbarer Tipp fehlt
    expect(screen.getByText(/ohne Auswahl, ohne Tipps/)).toBeTruthy();
  });

  it("setzt nach Neuladen beim Schritt fort, den der Server meldet", () => {
    setup([], { at: 3 });
    expect(screen.getByText("🙋 Bitte um die Rechnung.")).toBeTruthy();
  });
});
