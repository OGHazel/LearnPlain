"use client";
// Vokabelheft: eigene Wörter mit Gedächtnisstand, Filter nach Wortart, Suche auch nach Formen (tengo -> tener).
import { useEffect, useState } from "react";
import type { Garden, VocabEntry, WordDetail } from "@/models";
import * as learning from "@/services/learning";

export function memoryIcon(m: VocabEntry["recognize"]) {
  if (!m) return "·";
  return m.interval < 3 ? "🌱" : m.interval < 7 ? "🌿" : m.interval < 21 ? "🌳" : "🌲";
}

export function useVocab() {
  const [items, setItems] = useState<VocabEntry[] | null>(null);
  const [wt, setWt] = useState("");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  const [card, setCard] = useState<WordDetail | null>(null);
  const [garden, setGarden] = useState<Garden | null>(null);
  useEffect(() => { learning.garden().then(setGarden).catch(e => setError(e.message)); }, []);
  async function open(id: string) {
    setError("");
    try { setCard(await learning.wordCard(id)); } catch (e: any) { setError(e.message); }
  }
  useEffect(() => {
    const query = q.trim().length >= 2 ? q.trim() : "";
    const t = setTimeout(() => {
      setError("");
      learning.vocab({ wt, q: query }).then(setItems).catch(e => setError(e.message));
    }, query ? 250 : 0);
    return () => clearTimeout(t);
  }, [wt, q]);
  return { garden, items, wt, setWt, q, setQ, error, speak: learning.speak, card, open, close: () => setCard(null) };
}
