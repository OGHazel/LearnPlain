"use client";
// Formen-Trainer und Lernstapel: Übersicht laden, Runde starten.
import { useCallback, useEffect, useState } from "react";
import type { DecksOverview, FormsOverview } from "@/models";
import * as learning from "@/services/learning";

function useLoad<T>(get: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    get().then(setData).catch(e => setError(e.message));
  }, [get]);
  useEffect(load, [load]);
  return { data, error, reload: load };
}

export const formsHref = (tense: string, scope: string) => tense ? `/lernen?art=forms&code=${tense}&verben=${scope || "mine"}` : "/lernen?art=forms";
export const deckHref = (id: string) => `/lernen?art=deck&stapel=${encodeURIComponent(id)}`;

export function useForms() {
  const s = useLoad<FormsOverview>(learning.forms);
  const [choice, setChoice] = useState<"mine" | "all">("mine");
  return { ...s, scope: s.data?.own ? choice : "all", setScope: setChoice };
}
export const useDecks = () => useLoad<DecksOverview>(learning.decks);
