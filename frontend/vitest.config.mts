// Frontend-Tests: Verhalten von Controllern und Ansichten im simulierten Browser (jsdom).
// Läuft ohne Backend und Datenbank: Aufrufe an Server und Audio werden in den Tests ersetzt.
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  esbuild: { jsx: "automatic" },
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)) } },
  test: { environment: "jsdom", include: ["tests/**/*.test.{ts,tsx}"], restoreMocks: true },
});
