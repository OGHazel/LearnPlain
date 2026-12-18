import { tempo } from "./tempo";

// Vorgerenderte Clips abspielen. Das Tempo ändert der Browser, die Tonhöhe bleibt.
export function play(url?: string | null, rate = tempo()) {
  if (!url) return;
  const a = new Audio(url);
  a.playbackRate = rate;
  a.play().catch(() => {});
}
