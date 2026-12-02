import type { Attempt } from "@/models";

// Gemeinsame Schnittstelle aller Spiele: Inhalte rein, Antworten raus.
export type GameProps<T> = { items: T[]; params: Record<string, any>; tier: number; onDone: (attempts: Attempt[]) => void };
