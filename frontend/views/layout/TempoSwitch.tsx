"use client";
import { useTempo } from "@/controllers/useTempo";

export default function TempoSwitch() {
  const { rate, choose, tempos, auto, toggleAuto } = useTempo();
  return (
    <div className="seg tempo" role="group" aria-label="Vorlesen">
      <button title="Automatisch vorlesen" aria-label="Automatisch vorlesen" aria-pressed={auto}
        className={auto ? "on" : ""} onClick={toggleAuto}>▶</button>
      {tempos.map(t => (
        <button key={t.rate} title={t.title} aria-label={t.title} aria-pressed={rate === t.rate}
          className={rate === t.rate ? "on" : ""} onClick={() => choose(t.rate)}>{t.label}</button>
      ))}
    </div>
  );
}
