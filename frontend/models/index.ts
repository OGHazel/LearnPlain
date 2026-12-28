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

// ---------- Lernen: Einstufung, Tagesplan, Sitzung, Vokabelheft ----------
export type Chapter = "warm" | "neu" | "practice" | "apply" | "check" | "role";
export const CHAPTERS: Record<Chapter, { e: string; n: string }> = {
  warm: { e: "🔁", n: "Aufwärmen" }, neu: { e: "💡", n: "Neu" }, practice: { e: "✍️", n: "Üben" },
  apply: { e: "📖", n: "Anwenden" }, check: { e: "🎯", n: "Prüfung" }, role: { e: "🎭", n: "Rollenspiel" },
};

export type PlacementQuestion = { id: string; s: string; o: string[] };
/** Nächste Frage der Einstufung; question null heißt fertig. */
export type PlacementNext = { question: PlacementQuestion | null; lesson: number; lessons: number; number: number; per_lesson: number };
export type PlacementMode = "quick" | "open";
export type PlacementResult = { start: string | null; recognized: string[] };

export type LessonRef = { id: string; title: string; emoji: string };
export type Plan = { kind: "lesson" | "consolidate" | "review" | "check" | "entry"; label: string; due: number; due_words: number; more_words: number; new_words: number; chapters: Chapter[]; lesson: LessonRef | null };
export type WeekDay = { date: string; learned: boolean; today: boolean };
export type Today =
  | { needs_placement: true }
  | { needs_placement: false; day_no: number; done: boolean; plan: Plan; due_tomorrow: number; week: { goal: number; count: number; days: WeekDay[] };
      scenario: CurrentScenario | null; free: { forms: number; decks: number } };

// Szenarien: Bereitschaft der Wörter (fehlt / zu üben / sitzt) und Fortschritt in Einheiten
export type ScenarioWords = { ok: number; prac: number; miss: number; total: number; key_miss: number };
export type ScenarioSummary = { id: string; title: string; emoji: string; level: string; cluster: string; can: string;
  units: string[]; unit: number; done: boolean; words: ScenarioWords };
export type MissingWord = { id: string; es: string; de: string };
export type ScenarioDetail = ScenarioSummary & { missing: MissingWord[]; missing_more: MissingWord[] };
export type CurrentScenario = { id: string; title: string; emoji: string; unit: number; units: number; next: string };
export type SessionKind = "daily" | "scenario" | "prep" | "repair" | "pick" | "words" | "rule" | "relearn" | "learn" | "forms" | "deck";

// Fortschrittsseite
export type Merk = { f?: string; b?: string } | string | null;
export type Overview = {
  can: { text: string; source: "lesson" | "scenario" | "check"; placed: boolean; emoji?: string }[];
  cheat: { id: string; title: string; emoji: string; merk: Merk; interval: number | null; due: boolean }[];
  memory: { neu: number; waechst: number; sitzt: number; fest: number; total: number };
  sites: { code: string; label: string; count: number; repairable: boolean }[];
  sites_done: { code: string; label: string }[];   // durch eine gelungene Reparatur abgehakt
  sound_sites: { id: string; e?: string; t?: string; tip?: string; n: number; ok: number; rate: number }[];
  numbers: { days: number; rate: number | null; speed: number | null };
};
export type SpeedRound = { id: number; seconds: number; items: { s: string; o: string[] }[] };
export type SpeedResult = { correct: number; total: number; per_min: number; prev: number | null };
export type SimDay = { day: number; date: string; rest: boolean; kind?: string; label?: string; old?: number; neu?: number;
  events?: string[]; lesson?: string | null };
export type Simulation = { days: SimDay[]; memory: Overview["memory"] };

export type LessonStatus = LessonRef & { cluster: string; block: number; can: string; status: "learned" | "skipped" | "next" | "open" };

// Theorie als Blöcke (packages/spanisch/tools/build_lessons.py): Inline-Teile [Stil, Text], Stil "" | "b" | "i"
export type Inline = [string, string][];
export type TheoryBlock = { t: "p" | "note"; c: Inline } | { t: "table"; head: Inline[]; rows: Inline[][] };

export type WordCard = { id: string; es: string; de: string[]; wt: string; emoji: string; mn?: string; ex?: [string, string]; audio?: string | null };
export type Help = { first: string; len: number };
export type TaskItem = Record<string, any>;
export type LearnTask = { ch: Chapter; type: string; item: TaskItem; test?: boolean; info?: string; again?: boolean; repeat?: boolean };
export type LearnSessionData = { id: number; kind: Plan["kind"] | Exclude<SessionKind, "daily">; pos: number;
  deck?: { id: string; title: string } | null;
  repair?: { code: string; label: string } | null;
  scenario: { id: string; title: string; unit?: number; units?: number } | null; finished: boolean; lesson: LessonRef | null; chapters: Chapter[]; tasks: LearnTask[] };

export type Feedback = { exact?: string; why?: string; hint?: string; rule?: string; accent?: boolean; near?: boolean; note?: string;
  other?: boolean;  // anderes Wort mit derselben Bedeutung, exact ist das gesuchte
  plain?: boolean;  // Stapelkarte: Erklärung zum Lesen, erst auf Knopfdruck weiter
  ask_reason?: boolean; next?: string; answer?: number; checks?: { ok: boolean; label: string }[]; model?: string; codes?: string[];
  fb?: string; step_done?: boolean; next_step?: number | null;
  say?: string;  // vollständiger spanischer Satz nach der Antwort (Aufgabe 13)
  // Sprechen: Punkte, Wörter mit Ampel, Laut-Hinweise des Aussprache-Dienstes; Gehörtes
  score?: number; words?: { w: string; score: number; status: "g" | "y" | "r" }[];
  issues?: { id: string; word: string; g: string; exp: string; got: string }[]; heard?: string | null; unsure?: boolean };
export type SessionResult = { pct: number; new_cards: number; can: string | null; consolidate: boolean; due_tomorrow: number; words_left?: number;
  left?: number;  // forms, deck: heute noch fällig
  new?: number;   // deck: noch nie gesehene Karten
  repair?: { done: boolean; goal: number };
  check: { passed: boolean; pct: number; goal: number } | null;
  entry?: { lesson: string; passed: boolean; right: number; total: number };
  scenario?: { id: string; unit: number; units: number; done: boolean }; top_error: { code: string; label: string; count: number } | null };
export type RepeatOffer = { lesson: string; title: string; wrong: number; total: number };
export type AnswerResult = { ok: boolean | null; done: boolean; feedback: Feedback; next: number; inserted: number; finished: boolean;
  result: SessionResult | null; offer?: RepeatOffer | null };

export type Memory = { interval: number; reps: number; due: string } | null;
export type VocabEntry = { id: string; es: string; de: string[]; wt: string; emoji: string; recognize: Memory; produce: Memory };
// Frei lernen (Aufgabe 19)
export type DiscoverItem = VocabEntry & { cluster: string };
export type DiscoverPage = { total: number; page: number; items: DiscoverItem[] };
export type TenseInfo = { key: string; title: string; group: string; use: string; stages: number[]; due: number };
export type FormsOverview = { tenses: TenseInfo[]; own: number; verbs: number; due: number };
export type DeckInfo = { id: string; title: string; license: string; authors: string[]; total: number; new: number; due: number; stages: number[] };
export type DecksOverview = { decks: DeckInfo[]; problems: string[] };
// Vom Setzling zum Baum: Stufe nach dem Abstand der Wiederholungen in Tagen (Grenzen wie STAGES in garden.py)
export const STAGES = [
  { from: 0, e: "🌱", n: "Setzling", every: "fast täglich" },
  { from: 3, e: "🌿", n: "Jungpflanze", every: "alle paar Tage" },
  { from: 7, e: "🌳", n: "Jungbaum", every: "alle 1 bis 3 Wochen" },
  { from: 21, e: "🌲", n: "Großer Baum", every: "ab 3 Wochen" },
];
export const stage = (interval: number) => STAGES.findLast(s => interval >= s.from) ?? STAGES[0];
// Wortgarten: Wörter je Stufe (🌱🌿🌳🌲), heute fällige, Anteil der Tagessitzung, Rundengröße, Pflege pro Tag
export type Garden = { stages: number[]; total: number; due: number; daily: number; round: number; per_day: number };
export const words = (n: number) => `${n} ${n === 1 ? "Wort" : "Wörter"}`;
export const WT_NAMES: Record<string, string> = { N: "Nomen", V: "Verb", Adj: "Adjektiv", Adv: "Adverb", Chunk: "Wendung", "Präp": "Präposition", Konj: "Konjunktion", Pron: "Pronomen", Num: "Zahl", FW: "Fragewort", Interj: "Ausruf" };
export const ERROR_CODES: Record<string, string> = { GEN: "Genus und Artikel", KON: "Adjektiv-Anpassung", PER: "Verbendung / Person", TEM: "Zeitform", MOD: "Modus", SE: "ser oder estar", PP: "por oder para", PRE: "Präpositionen", PRO: "Pronomen", ORD: "Wortstellung", LEX: "Wortschatz", REG: "Register", ORT: "Akzente und Schreibung" };

// Wort antippen (Aufgabe 13): Bedeutungen genau dieser Form, Aussprache als Clip, falls gerendert
/** Wortkarte: alle Formen in Abschnitten; group fasst Zeiten zusammen (Vergangenheit …). */
export type FormSection = { title: string; group: string; use: string; rows: [string, string][] };
export type WordDetail = VocabEntry & { ex: [string, string]; mn: string; ff: string; audio: string | null; sections: FormSection[] };
/** Angetipptes Wort: gespeichert als word, new = stand noch nicht im Heft. */
export type TapResult = { word: { id: string; es: string } | null; new: boolean };
export type LookupResult = { form: string; audio: string | null; entries: { es: string; de: string[] }[] };
