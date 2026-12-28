/** Version der App. Gleich halten mit backend/config/version.py und CHANGELOG.md (prüft backend/tests/test_version.py). */
export const APP_VERSION = "1.2.1";
export type ServerVersion = { version: string; content: string | null };
