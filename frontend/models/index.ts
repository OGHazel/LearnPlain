// Model-Schicht des Frontends: Datentypen, wie sie die API liefert. Keine Logik.

export type Me = { username: string; is_staff: boolean };

export type Scenario = { n: number; title: string };
export type Slot = { id: number; game: string; name: string; focus: string; tiers: number[]; auto: boolean; ready: boolean };
export type Cluster = { id: string; level: string; title: string; blocks: string[]; scenarios: Scenario[]; word_count: number; slots: Slot[] };

export type ClusterProgress = { id: string; words: number; seen: number; mastered: number; rounds: number };
export type Progress = { due: number; clusters: ClusterProgress[] };

export type Tier = 1 | 2 | 3;
export const TIER_NAMES: Record<number, string> = { 1: "Einstieg", 2: "Mix", 3: "Boss" };

// Spielinhalte (Aufbau: backend/apps/games/services/round_builder.py)
export type ArtikelItem = { id: string; word: string; article: "el" | "la"; de: string; emoji: string; audio?: string | null };
export type FfItem = { id: string; es: string; claim: string; correct: boolean; truth: string; explain: string; audio?: string | null };
export type PuzzleItem = { id: string; de: string; es: string; tiles: string[]; solution: string[]; end: string; audio?: string | null };
export type GameItem = ArtikelItem | FfItem | PuzzleItem;

export type Round<T = GameItem> = {
  session_id: number | null; game: string; name: string; focus: string; tier: number;
  implemented: boolean; params: Record<string, any>; items: T[];
};

export type Attempt = { item_id: string; correct: boolean; answer?: string; ms?: number };
export type RoundResult = { correct: number; total: number; best: number; wrong: string[] };
