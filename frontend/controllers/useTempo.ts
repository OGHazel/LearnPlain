"use client";
// Vorlesetempo für den Umschalter in der Kopfzeile; die Wiedergabe liest es selbst aus services/tempo.
import { useEffect, useState } from "react";
import { TEMPOS, autoplay, saveAutoplay, saveTempo, tempo } from "@/services/tempo";

export function useTempo() {
  const [rate, setRate] = useState(1);
  const [auto, setAuto] = useState(true);
  useEffect(() => { setRate(tempo()); setAuto(autoplay()); }, []);
  function choose(next: number) { setRate(next); saveTempo(next); }
  function toggleAuto() { setAuto(!auto); saveAutoplay(!auto); }
  return { rate, choose, tempos: TEMPOS, auto, toggleAuto };
}
