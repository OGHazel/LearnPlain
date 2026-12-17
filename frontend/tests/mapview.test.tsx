// Weg: offene Lektionen lassen sich selbst wählen („Jetzt lernen“), gelernte und erkannte nicht.
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import MapView from "@/views/map/MapView";

vi.mock("@/controllers/useLessonMap", () => ({
  useLessonMap: () => ({
    clusters: [{ id: "A1-K1", level: "A1", title: "Erste Kontakte", scenarios: [] }], levels: ["A1"], error: "", reload: vi.fn(),
    lessonsOf: () => [
      { id: "L01", title: "Artikel und Genus", emoji: "🏷️", cluster: "A1-K1", status: "learned" },
      { id: "L02", title: "Plural und Adjektive", emoji: "🎨", cluster: "A1-K1", status: "next" },
      { id: "L03", title: "Präsens -ar", emoji: "🗣️", cluster: "A1-K1", status: "open" },
      { id: "L04", title: "Präsens -er/-ir", emoji: "🍽️", cluster: "A1-K1", status: "skipped" },
    ],
    isCurrent: () => true, isReached: () => true,
  }),
}));
vi.mock("@/controllers/useScenarios", () => ({
  useScenarios: () => ({ ofCluster: () => [], open: null, show: vi.fn(), close: vi.fn(), error: "", reload: vi.fn() }),
}));
vi.mock("@/views/layout/TabBar", () => ({ default: () => null }));
afterEach(cleanup);

it("bietet „Jetzt lernen“ nur für offene Lektionen an, mit Link zur Zusatzsitzung", () => {
  render(<MapView />);
  const links = screen.getAllByRole("link", { name: /Jetzt lernen/ });
  expect(links.map(a => a.getAttribute("href"))).toEqual(["/lernen?art=pick&lektion=L02", "/lernen?art=pick&lektion=L03"]);
  const learned = screen.getByText(/Artikel und Genus/).closest("div")!;
  expect(within(learned).queryByRole("link", { name: /Jetzt lernen/ })).toBeNull();
});
