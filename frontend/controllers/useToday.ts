"use client";
// Tagesplan für „Heute“. Ohne Einstufung geht es direkt zur Begrüßung.
import { useCallback, useEffect, useState } from "react";
import type { Today } from "@/models";
import * as learning from "@/services/learning";

export function useToday() {
  const [data, setData] = useState<Extract<Today, { needs_placement: false }> | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    learning.today()
      .then(d => { if (d.needs_placement) window.location.href = "/start"; else setData(d); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(load, [load]);
  return { data, error, reload: load };
}
