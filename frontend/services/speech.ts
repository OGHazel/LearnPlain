// Sprechen: Status des Aussprache-Dienstes, Aufnahme als WAV (16 kHz mono, wie der Dienst sie erwartet),
// freie Erkennung über den Dienst und Spracherkennung des Browsers als Ersatz.
import { request } from "./http";

export type SpeechHealth = { available: boolean; assess: boolean; stt: boolean };
export const health = () => request<SpeechHealth>("/speech/health");

export function stt(wav: Blob) {
  const f = new FormData();
  f.append("audio", wav, "rec.wav");
  return request<{ text: string }>("/speech/stt", { method: "POST", body: f });
}

export const canRecord = () =>
  typeof window !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

/** Aufnahme (webm/ogg aus MediaRecorder) in WAV 16 kHz mono PCM16 umwandeln. */
export async function toWav(blob: Blob): Promise<Blob> {
  const ctx = new AudioContext();
  const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  await ctx.close();
  const rate = 16000;
  const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * rate)), rate);
  const src = off.createBufferSource();
  src.buffer = decoded;
  src.connect(off.destination);
  src.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  const buf = new ArrayBuffer(44 + pcm.length * 2);
  const v = new DataView(buf);
  const str = (o: number, s: string) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  str(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); str(8, "WAVE"); str(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data");
  v.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, pcm[i])) * 0x7fff, true);
  return new Blob([buf], { type: "audio/wav" });
}

type Recognition = { lang: string; interimResults: boolean; maxAlternatives: number; start(): void; stop(): void;
  onresult: ((e: any) => void) | null; onerror: ((e: any) => void) | null; onend: (() => void) | null };

function recognitionCtor(): (new () => Recognition) | null {
  if (typeof window === "undefined") return null;
  const w = window as any;
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}
export const canRecognize = () => recognitionCtor() !== null;

/** Ein Satz über die Spracherkennung des Browsers (Ersatz, wenn der Aussprache-Dienst fehlt). */
export function recognize(): { result: Promise<string>; stop: () => void } {
  const Ctor = recognitionCtor();
  if (!Ctor) return { result: Promise.reject(new Error("Spracherkennung im Browser nicht verfügbar")), stop: () => {} };
  const r = new Ctor();
  r.lang = "es-ES"; r.interimResults = false; r.maxAlternatives = 1;
  const result = new Promise<string>((resolve, reject) => {
    let text = "";
    r.onresult = e => { text = Array.from(e.results).map((x: any) => x[0].transcript).join(" "); };
    r.onerror = e => reject(new Error(e.error === "not-allowed" ? "Mikrofon nicht erlaubt" : "Nichts verstanden"));
    r.onend = () => resolve(text);
  });
  r.start();
  return { result, stop: () => r.stop() };
}
