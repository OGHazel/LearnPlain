"use client";
import { useTempo } from "@/controllers/useTempo";

export default function TempoSwitch() {
  const { rate, choose, tempos } = useTempo();
  return (
    <div className="seg tempo" role="group" aria-label="Vorlesetempo">
      {tempos.map(t => (
        <button key={t.rate} title={t.title} aria-label={t.title} aria-pressed={rate === t.rate}
          className={rate === t.rate ? "on" : ""} onClick={() => choose(t.rate)}>{t.label}</button>
      ))}
    </div>
  );
}
