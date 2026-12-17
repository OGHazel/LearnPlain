"use client";
// Zeitraffer: der echte Planer auf einer Kopie des eigenen Stands, drei Wochen im Schnelldurchlauf.
import { useCallback, useEffect, useState } from "react";
import type { Simulation } from "@/models";
import * as learning from "@/services/learning";

export function useSimulation(days = 21) {
  const [sim, setSim] = useState<Simulation | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError(""); setSim(null);
    learning.simulation(days).then(setSim).catch(e => setError(e.message));
  }, [days]);
  useEffect(load, [load]);
  return { sim, error, reload: load };
}
