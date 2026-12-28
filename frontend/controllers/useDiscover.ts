"use client";
// Entdecken: alle Wörter des Kurses stöbern, bis zu 20 aussuchen, merken oder gleich lernen.
import { useCallback, useEffect, useRef, useState } from "react";
import type { Cluster, DiscoverItem } from "@/models";
import { words } from "@/models";
import * as content from "@/services/content";
import * as learning from "@/services/learning";

export const MAX_PICK = 20;
export type Filters = { level: string; cluster: string; wt: string; q: string; fresh: boolean };

export function useDiscover() {
  const [filters, setFilters] = useState<Filters>({ level: "", cluster: "", wt: "", q: "", fresh: true });
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [items, setItems] = useState<DiscoverItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);   // solange kein „Mehr laden“: Es hinge an der alten Liste
  const [picked, setPicked] = useState<string[]>([]);
  const [full, setFull] = useState(false);
  const [error, setError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const run = useRef(0);   // nur die jüngste Anfrage zählt, sonst mischt sich eine langsame alte Seite dazu

  const load = useCallback(async (offset: number) => {
    const mine = ++run.current;
    setError(""); setLoading(true);
    try {
      const r = await learning.discover({ ...filters, q: filters.q.trim(), offset });
      if (mine !== run.current) return;
      setTotal(r.total);
      setItems(old => offset ? [...(old ?? []), ...r.items] : r.items);
    } catch (e: any) { if (mine === run.current) setError(e.message); }
    finally { if (mine === run.current) setLoading(false); }
  }, [filters]);
  useEffect(() => {
    const t = setTimeout(() => load(0), filters.q ? 250 : 0);
    return () => clearTimeout(t);
  }, [load, filters.q]);
  useEffect(() => { content.listClusters().then(setClusters).catch(() => {}); }, []);   // ohne Themen geht Stöbern auch

  function set(change: Partial<Filters>) {
    setLoading(true);
    setFilters(f => ({ ...f, ...change, ...("level" in change ? { cluster: "" } : {}) }));
  }
  function toggle(id: string) {
    setNote("");
    if (picked.includes(id)) { setFull(false); setPicked(picked.filter(x => x !== id)); }
    else if (picked.length >= MAX_PICK) setFull(true);
    else setPicked([...picked, id]);
  }
  function clear() { setPicked([]); setFull(false); }
  async function save(now: boolean) {
    if (busy || !picked.length) return;
    setBusy(true); setSaveError("");
    try {
      if (now) { await learning.startSession("learn", { words: picked }); window.location.href = "/lernen?art=learn"; return; }
      const r = await learning.rememberWords(picked);
      setNote(`🌱 ${words(r.added)} gemerkt. Ab morgen in der Wiederholung.`);
      clear();
      load(0);
    } catch (e: any) { setSaveError(e.message); }
    finally { setBusy(false); }
  }
  const levels = [...new Set(clusters.map(c => c.level))];
  const topics = clusters.filter(c => !filters.level || c.level === filters.level);
  return { filters, set, levels, topics, items, total, loading, picked, toggle, clear, full, note, busy, error, saveError, save, hideNote: () => setNote(""),
    more: () => load(items?.length ?? 0), retry: () => load(0), speak: learning.speak };
}
