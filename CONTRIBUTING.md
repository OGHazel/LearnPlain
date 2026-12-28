# Mitmachen

Schön, dass du hier bist. Code, Kommentare, Commits und PRs sind auf Deutsch.

## Loslegen

1. Repo forken und nach dem [README](README.md) starten (Docker oder Abschnitt „Entwicklung ohne Docker“).
2. Branch anlegen, ändern, prüfen, PR gegen `main` öffnen. Bei größeren Vorhaben vorher ein Issue, das spart allen Arbeit.

## Was wohin gehört

| Du willst | Ort |
|---|---|
| Einen Fehler im Spanischkurs beheben | `packages/spanisch/` (Quelldateien `*.txt`, `*.yaml`, danach neu bauen) |
| Eigene Inhalte ergänzen | eigener Ordner unter `packages/`, Aufbau in [packages/README.md](packages/README.md) |
| Die App ändern | `backend/` und `frontend/`, Schichten in [ARCHITECTURE.md](ARCHITECTURE.md) |

## Regeln

- **Erst der Test, dann der Code.** Bei einem Fehler stellt der Test ihn nach. Tests nie nur anpassen, damit sie grün werden.
- **Antworten bewertet der Server.** Lösungen gehen nicht an den Browser, bevor geantwortet wurde.
- **Erzeugte JSON-Dateien nie von Hand ändern**, sondern `sh packages/spanisch/tools/rebuild_all.sh` ausführen.
- **Keine Geheimnisse** in Code oder `.env`, dafür gibt es `secrets/`.
- **Neue Abhängigkeit?** Bitte begründen und die Lizenz in [DRITTLIZENZEN.md](DRITTLIZENZEN.md) eintragen. Pakete unter GPL
  gehören nicht in `backend/requirements.txt`.

## Vor dem PR

```bash
cd backend && pip install -r requirements-dev.txt && pytest          # braucht PostgreSQL
ruff check . && ruff format --check backend packages/spanisch/tools speech
python packages/spanisch/tools/check_content.py                      # 0 Fehler
cd frontend && npm test && npm run typecheck && npm run check:arch
```

Die CI prüft dasselbe und noch etwas mehr. Gemergt wird per Rebase.

## Inhalte, auch mit KI

KI-Hilfe ist in Ordnung, der Spanischkurs ist selbst größtenteils so entstanden. Prüfe aber, was du einreichst: Falsches
Material lernen andere auswendig. Schreib in den PR, was du womit geprüft hast, und übernimm nichts aus Büchern oder
Kursen, deren Lizenz das nicht erlaubt.

## Lizenz deiner Beiträge

Code kommt unter [MIT](LICENSE), Beiträge zum Spanischkurs unter [CC BY 4.0](packages/spanisch/LICENSE). Mit dem PR
stimmst du dem zu.
