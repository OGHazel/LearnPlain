"use client";
// Vorlesetempo für den Umschalter in der Kopfzeile; die Wiedergabe liest es selbst aus services/tempo.
import { useEffect, useState } from "react";
import { TEMPOS, saveTempo, tempo } from "@/services/tempo";

export function useTempo() {
  const [rate, setRate] = useState(1);
  useEffect(() => { setRate(tempo()); }, []);
  function choose(next: number) { setRate(next); saveTempo(next); }
  return { rate, choose, tempos: TEMPOS };
}
