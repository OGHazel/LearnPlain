// Aufgabe 13: Die Sitzung liest neue spanische Aufgaben vor und nach der Antwort den vollständigen Satz.
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const speak = vi.fn(async () => {});
const answer = vi.fn();
const getSession = vi.fn();
const whenQuiet = vi.fn(async () => {});
vi.mock("@/services/learning", () => ({
  startSession: vi.fn(async () => SESSION),
  getSession: (...a: unknown[]) => getSession(...a),
  answer: (...a: unknown[]) => answer(...a),
  speak: (...a: unknown[]) => speak(...(a as [])),
  whenQuiet: () => whenQuiet(),
}));


import { useLearnSession } from "@/controllers/useLearnSession";
import { saveAutoplay } from "@/services/tempo";

const SESSION = {
  id: 1, kind: "daily", pos: 0, chapters: ["practice"], scenario: null, finished: false, lesson: null,
  tasks: [
    { ch: "practice", type: "vmc", item: { es: "la mesa", o: ["Tisch", "Stuhl"] } },
    { ch: "practice", type: "choice", item: { s: "Me ___ Jonas.", o: ["llamo", "tengo"] } },
  ],
};
const res = (over: object) => ({ ok: true, done: true, feedback: {}, next: 1, inserted: 0, finished: false, result: null, ...over });

beforeEach(() => { localStorage.clear(); speak.mockClear(); answer.mockReset(); getSession.mockReset(); whenQuiet.mockReset(); });
afterEach(cleanup);

it("liest die neue Aufgabe beim Erscheinen vor", async () => {
  renderHook(() => useLearnSession("daily"));
  await waitFor(() => expect(speak).toHaveBeenCalledWith("la mesa"));
  expect(speak).toHaveBeenCalledTimes(1);
});

it("ausgeschaltet: nichts wird automatisch vorgelesen", async () => {
  saveAutoplay(false);
  const h = renderHook(() => useLearnSession("daily"));
  await waitFor(() => expect(h.result.current.task).toBeTruthy());
  answer.mockResolvedValue(res({ feedback: { say: "Me llamo Jonas." } }));
  await act(async () => { await h.result.current.send({ o: 0 }); });
  expect(speak).not.toHaveBeenCalled();
});

it("nach der Antwort: erst den Satz zu Ende sprechen, dann weiter", async () => {
  const h = renderHook(() => useLearnSession("daily"));
  await waitFor(() => expect(speak).toHaveBeenCalledTimes(1));
  let finish = () => {};
  speak.mockImplementationOnce(() => new Promise<void>(r => { finish = r; }));
  answer.mockResolvedValue(res({ feedback: { say: "Me llamo Jonas." } }));
  getSession.mockResolvedValue({ ...SESSION, pos: 1 });
  await act(async () => { await h.result.current.send({ o: 0 }); });
  expect(speak).toHaveBeenLastCalledWith("Me llamo Jonas.", null, true);
  await new Promise(r => setTimeout(r, 1200));
  expect(getSession).not.toHaveBeenCalled();  // spricht noch
  await act(async () => { finish(); await new Promise(r => setTimeout(r, 500)); });
  expect(getSession).toHaveBeenCalledTimes(1);
});

it("Rollenspiel zu Ende: erst weiter, wenn der Schlusssatz des Gegenübers verklungen ist", async () => {
  // Changes after CR 13: die nächste Aufgabe schnitt die Verabschiedung nach 900 ms ab
  const startSession = (await import("@/services/learning")).startSession as unknown as ReturnType<typeof vi.fn>;
  startSession.mockResolvedValueOnce({ ...SESSION, tasks: [{ ch: "scene", type: "role", item: { steps: [], at: 0 } }, SESSION.tasks[0]] });
  let quiet = () => {};
  whenQuiet.mockImplementation(() => new Promise<void>(r => { quiet = r; }));
  const h = renderHook(() => useLearnSession("daily"));
  await waitFor(() => expect(h.result.current.task?.type).toBe("role"));
  answer.mockResolvedValue(res({ feedback: { step_done: true, next_step: null } }));
  getSession.mockResolvedValue({ ...SESSION, pos: 1 });
  await act(async () => { await h.result.current.send({ text: "Adiós" }); });
  await new Promise(r => setTimeout(r, 1200));
  expect(getSession).not.toHaveBeenCalled();  // „¡Hasta luego!“ läuft noch
  await act(async () => { quiet(); await new Promise(r => setTimeout(r, 500)); });
  expect(getSession).toHaveBeenCalledTimes(1);
});

// ---------- Rollenspiel: das Gegenüber spricht ----------
import { render } from "@testing-library/react";
import RoleTask from "@/views/learn/RoleTask";

vi.mock("@/controllers/useSpeaking", () => ({
  speechWay: async () => "none",
  useRecorder: () => ({ state: "idle", error: "", dictate: vi.fn(), stop: vi.fn() }),
}));

it("Rollenspiel: Sätze des Gegenübers werden der Reihe nach vorgelesen", async () => {
  const say = vi.fn(async () => {});
  const steps = [
    { who: "👩 Lucía", es: "¡Hola!", de: "Hallo!" },
    { who: "👩 Lucía", es: "¿Cómo te llamas?", de: "Wie heißt du?" },
    { you: "type", q: "Sag deinen Namen." },
  ];
  render(<RoleTask kind="role" item={{ steps, title: "Kennenlernen", at: 2 }} last={null} busy={false}
    send={vi.fn()} cont={vi.fn()} speak={say} way="none" />);
  await waitFor(() => expect(say).toHaveBeenCalledTimes(2));
  expect(say.mock.calls).toEqual([["¡Hola!", null, true], ["¿Cómo te llamas?", null, true]]);
});
