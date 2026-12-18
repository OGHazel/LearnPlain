// Was beim Erscheinen einer Aufgabe vorgelesen wird (Aufgabe 13). Nur Spanisch, das ohnehin zu sehen
// oder zu hören ist: Lückensätze und Aufgaben mit deutscher Vorgabe bleiben stumm, sonst wäre die Lösung
// zu hören. Den vollständigen Satz liest der Server nach der Antwort vor (feedback.say).
import { useEffect, useRef } from "react";
import type { LearnTask } from "@/models";
import { autoplay } from "@/services/tempo";

const spoken = (s: string) => s.replace(/\s*\([^)]*\)/g, "").trim();

export function autoText(task: LearnTask): string | null {
  const it = task.item as Record<string, any>;
  switch (task.type) {
    case "vmc": case "vflip": case "vsyn": case "parrot": case "dict":
      return typeof it.es === "string" ? spoken(it.es) : null;
    case "pair":
      return typeof it.say === "string" ? it.say : null;
    default:
      return null;
  }
}

/** Rollenspiel: neu sichtbare Sätze des Gegenübers nacheinander vorlesen (wenn Automatisch an ist). */
export function useSpeakLines(lines: string[], speak: (t: string, url?: string | null, wait?: boolean) => unknown) {
  const done = useRef(0);
  useEffect(() => {
    if (lines.length <= done.current) return;
    const fresh = lines.slice(done.current);
    done.current = lines.length;
    if (!autoplay()) return;
    (async () => { for (const l of fresh) await speak(l, null, true); })();
  }, [lines, speak]);
}
