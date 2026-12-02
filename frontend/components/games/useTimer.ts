"use client";
import { useEffect, useRef, useState } from "react";

// Countdown pro Karte. sec <= 0 bedeutet: kein Zeitdruck.
export function useTimer(sec: number, key: unknown, onTimeout: () => void) {
  const [left, setLeft] = useState(1);
  const cb = useRef(onTimeout); cb.current = onTimeout;
  useEffect(() => {
    if (!sec) return;
    const start = Date.now(); setLeft(1);
    const id = setInterval(() => {
      const f = 1 - (Date.now() - start) / (sec * 1000);
      setLeft(Math.max(0, f));
      if (f <= 0) { clearInterval(id); cb.current(); }
    }, 50);
    return () => clearInterval(id);
  }, [sec, key]);
  return left;
}
