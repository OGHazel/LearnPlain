// Prüft die Schichtregeln des Frontends (Details in ARCHITECTURE.md):
//   models       importieren nichts aus dem Projekt
//   services     nur models und andere services
//   controllers  models, services, controllers – nie views
//   views        models, controllers, views – nie services
//   app          (Routen) nur views
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ALLOWED = {
  models: [],
  services: ["models", "services"],
  controllers: ["models", "services", "controllers"],
  views: ["models", "controllers", "views"],
  app: ["views"],
};
const root = new URL("..", import.meta.url).pathname;
const walk = d => readdirSync(d).flatMap(f => {
  const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : /\.(ts|tsx)$/.test(f) ? [p] : [];
});
let bad = 0;
for (const layer of Object.keys(ALLOWED)) {
  for (const file of walk(join(root, layer))) {
    const src = readFileSync(file, "utf8");
    for (const m of src.matchAll(/from\s+["']@\/([a-z]+)/g)) {
      if (!ALLOWED[layer].includes(m[1])) {
        console.error(`✗ ${relative(root, file)}: ${layer} darf nicht aus ${m[1]} importieren`);
        bad++;
      }
    }
  }
}
if (bad) process.exit(1);
console.log("Schichtregeln eingehalten");
