// Pflicht-Tests im Frontend: Vitest laufen lassen und das Ergebnis selbst auswerten. Übersprungene
// oder offene Tests (skip, skipIf, todo – in jedem Ordner) lassen den Lauf scheitern; sonst wird
// unbemerkt grün, was gar nicht geprüft hat. Weitere Argumente (z. B. JUnit in der CI) gehen an Vitest.
import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const result = fileURLToPath(new URL("../reports/vitest-result.json", import.meta.url));
mkdirSync(fileURLToPath(new URL("../reports", import.meta.url)), { recursive: true });

const extra = process.argv.slice(2);
const reporters = extra.some(a => a.startsWith("--reporter")) ? [] : ["--reporter=default"];
const run = spawnSync(process.execPath, [fileURLToPath(new URL("../node_modules/vitest/vitest.mjs", import.meta.url)),
  "run", ...reporters, ...extra, "--reporter=json", `--outputFile.json=${result}`], { cwd: root, stdio: "inherit" });
if (run.status !== 0) process.exit(run.status ?? 1);

const r = JSON.parse(readFileSync(result, "utf8"));
const skipped = r.testResults.flatMap(f => f.assertionResults
  .filter(t => t.status === "pending" || t.status === "skipped" || t.status === "todo")
  .map(t => `${f.name.replace(root, "")}: ${t.fullName}`));
if (skipped.length) {
  console.error(`\n✗ ${skipped.length} Test(s) übersprungen – Pflicht-Tests dürfen nicht überspringen:`);
  skipped.forEach(s => console.error(`  ${s}`));
  process.exit(1);
}
console.log(`✓ ${r.numPassedTests} Tests, keiner übersprungen`);
