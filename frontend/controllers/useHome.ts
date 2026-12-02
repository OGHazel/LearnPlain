"use client";
import { useEffect, useState } from "react";
import type { Cluster, Progress } from "@/models";
import { listClusters } from "@/services/content";
import { summary } from "@/services/progress";

export function useHome() {
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [progress, setProgress] = useState<Progress | null>(null);
  useEffect(() => { listClusters().then(setClusters); summary().then(setProgress); }, []);
  const levels = Array.from(new Set(clusters.map(c => c.level)));
  const progressOf = (id: string) => progress?.clusters.find(x => x.id === id);
  return { clusters, progress, levels, progressOf };
}
