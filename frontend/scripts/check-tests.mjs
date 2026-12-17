// Pflicht-Tests im Frontend: .skip/.todo/.only in frontend/tests sind verboten, sonst wird unbemerkt grün,
// was gar nicht geprüft hat (.only würde alle anderen Tests still überspringen).
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const dir = new URL("../tests", import.meta.url).pathname;
let bad = 0;
for (const f of readdirSync(dir).filter(n => /\.test\.tsx?$/.test(n))) {
  readFileSync(join(dir, f), "utf8").split("\n").forEach((line, i) => {
    if (/\b(it|test|describe)\.(skip|todo|only)\b|\bx(it|describe)\(/.test(line)) {
      console.error(`✗ tests/${f}:${i + 1}: übersprungener oder exklusiver Test`);
      bad++;
    }
  });
}
if (bad) process.exit(1);
console.log("Keine übersprungenen Tests");
