"use client";
// Wort antippen (Aufgabe 13): Bedeutungen einer Form vom Server, je Form nur einmal gefragt.
import { useState } from "react";
import type { LookupResult } from "@/models";
import * as learning from "@/services/learning";

const cache = new Map<string, LookupResult>();

export function useWordPopup() {
  const [open, setOpen] = useState<number | null>(null);   // Position des angetippten Worts im Text
  const [data, setData] = useState<LookupResult | null>(null);
  const [error, setError] = useState("");

  async function show(pos: number, word: string): Promise<LookupResult | null> {
    if (open === pos) { close(); return null; }
    const form = word.toLowerCase();
    setOpen(pos); setError(""); setData(cache.get(form) ?? null);
    try {
      const d = cache.get(form) ?? await learning.lookup(form);
      cache.set(form, d);
      setData(d);
      return d;
    } catch (e: any) { setError(e.message); return null; }
  }
  function close() { setOpen(null); setData(null); }
  return { open, data, error, show, close };
}
