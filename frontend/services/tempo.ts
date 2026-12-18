// Vorlesetempo, pro Browser gemerkt (wie der Mikrofon-Schalter). Gilt für Clips und Browserstimme.
const KEY = "lp.tempo";
export const TEMPOS = [
  { rate: 1, label: "1×", title: "Normales Tempo" },
  { rate: 0.85, label: "🐢", title: "Langsamer (0,85)" },
  { rate: 0.75, label: "🐌", title: "Sehr langsam (0,75)" },
] as const;

/** Gespeichertes Tempo; alles außer den drei Stufen gilt als normal. */
export function tempo(): number {
  try {
    const v = Number(localStorage.getItem(KEY));
    return TEMPOS.some(t => t.rate === v) ? v : 1;
  } catch { return 1; }
}

export function saveTempo(rate: number) {
  try { localStorage.setItem(KEY, String(rate)); } catch { /* privater Modus: gilt nur bis zum Neuladen */ }
}

// Automatisch vorlesen (Aufgabe 13): an, bis man es in der Kopfzeile ausschaltet.
const AUTO = "lp.auto";
export function autoplay(): boolean {
  try { return localStorage.getItem(AUTO) !== "off"; } catch { return true; }
}
export function saveAutoplay(on: boolean) {
  try { localStorage.setItem(AUTO, on ? "on" : "off"); } catch { /* privater Modus: gilt nur bis zum Neuladen */ }
}
