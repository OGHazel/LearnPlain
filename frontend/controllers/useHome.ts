"use client";
// Fortschritt: Kann-Sätze, Spickzettel, Gedächtnis, Baustellen, Zahlen und der Stand je Cluster.
import { useCallback, useEffect, useState } from "react";
import type { Cluster, Overview, Progress } from "@/models";
import { listClusters } from "@/services/content";
import { overview, summary } from "@/services/progress";

export function useHome() {
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [view, setView] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    Promise.all([listClusters(), summary(), overview()])
      .then(([c, p, o]) => { setClusters(c); setProgress(p); setView(o); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(load, [load]);
  const levels = Array.from(new Set(clusters.map(c => c.level)));
  const progressOf = (id: string) => progress?.clusters.find(x => x.id === id);
  const canSpeed = (view?.cheat.length ?? 0) >= 2;
  return { clusters, progress, view, levels, progressOf, canSpeed, error, reload: load };
}
