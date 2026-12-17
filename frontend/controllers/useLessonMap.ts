"use client";
// Weg: Cluster als Stationen, darin die Lektionen mit Stand, Szenarien (noch gesperrt), freies Üben.
import { useCallback, useEffect, useState } from "react";
import type { Cluster, LessonStatus } from "@/models";
import { listClusters } from "@/services/content";
import * as learning from "@/services/learning";

export function useLessonMap() {
  const [clusters, setClusters] = useState<Cluster[] | null>(null);
  const [lessons, setLessons] = useState<LessonStatus[]>([]);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    Promise.all([listClusters(), learning.lessons()]).then(([c, l]) => { setClusters(c); setLessons(l); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(load, [load]);
  const levels = Array.from(new Set((clusters ?? []).map(c => c.level)));
  const lessonsOf = (cid: string) => lessons.filter(l => l.cluster === cid);
  const isCurrent = (cid: string) => lessonsOf(cid).some(l => l.status === "next");
  const isReached = (cid: string) => lessonsOf(cid).some(l => l.status !== "open");
  return { clusters, levels, lessonsOf, isCurrent, isReached, error, reload: load };
}
