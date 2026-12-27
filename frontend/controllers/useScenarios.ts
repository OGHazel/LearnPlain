"use client";
// Szenarien auf dem Weg: Liste mit Fortschritt und Wort-Bereitschaft, Detailbogen mit fehlenden Wörtern.
import { useCallback, useEffect, useState } from "react";
import type { ScenarioDetail, ScenarioSummary } from "@/models";
import * as learning from "@/services/learning";

/** Vorbereitung empfehlen, solange wichtige Wörter fehlen. Die übrigen lassen sich im Szenario antippen. */
export const needsPrep = (s: ScenarioSummary) => s.words.key_miss > 0;
export const learnHref = (kind: "scenario" | "prep", id: string) => `/lernen?art=${kind}&szenario=${encodeURIComponent(id)}`;

export function useScenarios() {
  const [list, setList] = useState<ScenarioSummary[] | null>(null);
  const [open, setOpen] = useState<ScenarioDetail | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    learning.scenarios().then(setList).catch(e => setError(e.message));
  }, []);
  useEffect(load, [load]);
  async function show(id: string) {
    try { setOpen(await learning.scenario(id)); } catch (e: any) { setError(e.message); }
  }
  const ofCluster = (cid: string) => (list ?? []).filter(s => s.cluster === cid);
  return { list, ofCluster, open, show, close: () => setOpen(null), error, reload: load };
}
