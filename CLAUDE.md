# LearnPlain – Projektregeln

Spanisch-Lern-App für deutschsprachige Lernende. Sprache in Code-Kommentaren, Commits, PRs und Reviews: Deutsch.

## Aufbau
- `backend/`: Django 6 + Django Ninja. Je App MVC-Schichten: `models/`, `schemas/`, `services/`, `controllers/`. Logik gehört in `services/`, Controller bleiben dünn.
- `frontend/`: Next.js 16. `app/` enthält nur Routen; `models/`, `services/`, `controllers/` (Hooks), `views/`. Die Schichtregeln prüft `npm run check:arch`.
- `packages/`: Inhaltspakete, je Ordner eins mit Steckbrief `paket.toml` (`packages/README.md`). Pakete sind reine Daten, der Import führt nichts daraus aus.
- `packages/spanisch/`: der Kurs. Quelldateien (`*.txt`, `*.yaml`) und daraus erzeugte JSON-Dateien. Erzeugtes nie von Hand ändern, sondern `sh packages/spanisch/tools/rebuild_all.sh` ausführen; `python packages/spanisch/tools/check_content.py` muss 0 Fehler melden.
- PostgreSQL 16 ist Datenbank und Cache. Geheimnisse kommen aus Docker Secrets, nie aus Code oder `.env`.

## Regeln
- Testgetrieben: Logik bekommt pytest-Tests in `backend/tests/`, Frontend-Verhalten Vitest-Tests in `frontend/tests/`. Einen Test nie nur anpassen, damit er grün wird.
- Neue Migration: in `backend/tests/test_upgrade.py` einen Release-Stand mit Bestandsdaten ergänzen (alten Stand befüllen, migrieren, prüfen).
- Bewertung von Antworten passiert auf dem Server; Lösungen gehen nie ungeprüft an den Client.
- Jede API-Eingabe hat Typ- und Längengrenzen im Schema. Falsche Eingaben ergeben 4xx, nie 500.
- Keine neuen Abhängigkeiten ohne Begründung; Lizenz in `DRITTLIZENZEN.md` eintragen. Kein GPL-Paket in `backend/requirements.txt` (Code ist MIT, der Kurs CC BY 4.0).
- `requirements.txt` ist die Laufzeit, `requirements-dev.txt` Tests und CI, `requirements-piper.txt` und `-kokoro.txt` die Stimmen.
- `DJANGO_DEBUG=1` ist im Entwicklungsmodus gewollt und kein Finding.
- Commits ohne Co-Author- oder Session-Zeilen.

## Aufgaben und Commits
- Jeder Plan und jede neue Aufgabe bekommt die nächste fortlaufende Aufgabennummer.
- Je Aufgabe genau ein Commit, Betreff `Aufgabe <Nr>: <was sich ändert>`, im Text kurz die Teile und warum.
  Zwischenstände werden vor dem Push zu diesem einen Commit zusammengefasst.
- Korrekturen nach einem Code Review oder roter CI: `Changes after CR <Nr>: <was>`, auch hier je Befund ein Commit.
- Version: jede Aufgabe erhöht die mittlere Zahl (1.1.0), Korrekturen die letzte (1.0.1). Gleich in `backend/config/version.py`,
  `frontend/models/version.ts` und zuoberst in `CHANGELOG.md`; `test_version.py` prüft das.
- Gemergt wird per Rebase, damit die Commits auf `main` erhalten bleiben (Regelset: nur Rebase, lineare Historie).
- Vergeben: 1 Windows-Setup (#8) · 2 Täglich lernen (#9) · 3 CI (#10) · 4 Update Next 16/TS 7/Node 24/Python 3.14 (#25) · 5 Einstufung neu, Nachschub, Szenarien, Fortschritt, Sprechen (#27) · 6 Testlücken (#26) · 7 Neustoff spätestens alle 3 Tage, Lektion selbst wählen (#28) · 8 CI: mypy, ruff format, Pflicht-Tests, Reports, ein Workflow (#28) · 9 Lesen im Szenario, Einstufung streut, Durchlauf-Test (#29) · 10 Lektionen L08–L38, Lesetexte, Szenarien durchgesehen (#30) · 11 Vorlesetempo 1×, 🐢 0,85, 🐌 0,75, schnelleres Audio-Rendern (#31) · 12 geht in 18 auf · 13 Alles auf Spanisch vorlesen, Wörter antippen (#32) · 14 Vokabelheft und Wörterbuch: Wortformen, Wortkarte, angetippte Wörter, Szenario-Zählung, Wortgarten (12 Wörter am Tag, Rest unter „Wörter“), Versionierung (#35) · 15 Kokoro-Render-Container mit Python 3.12, paralleles Rendern · 16 Minispiele, geht in 20 auf · 17 Inhalts-Check: Einstufung 2 von 3, Antworten mischen, Bewertung, rund 90 Inhaltsfehler (#34) · 18 Offen und modular: MIT, Inhaltspakete, Piper optional, Aufräumen (#36) · 19 Frei lernen: Wörter entdecken, Formen-Trainer, Lernstapel (#37) · 20 Spiele als Pakete, eigene Repos (geplant) · 21 MCP für Inhalte und Spiele (geplant) · 22 Backup und Kleinkram (geplant) · nächste: 23

## Prüfungen (`.github/workflows/ci.yml`)
Ein Workflow, alle Jobs prüfen dieselbe SHA. Pflicht im Regelset ist nur der Abschluss-Job „Alle Prüfungen“,
der rot wird, sobald ein Job nicht grün ist. JUnit-Reports und Coverage hängen als Artefakte am Lauf.
- Tests: `cd backend && python -m pytest -q` (braucht PostgreSQL). Pflicht-Tests: `--strict-markers`, ein übersprungener Test lässt den Lauf scheitern (Backend: conftest, Frontend: `scripts/test.mjs` wertet das Vitest-Ergebnis aus)
- Upgrade: `cd backend && python -m pytest -q -m migrations` (eigener Job, baut das Schema um)
- Durchlauf: `cd backend && python -m pytest -q -m walkthrough` (eigener Job: jede Lektion und jedes Szenario komplett gespielt)
- Frontend: `cd frontend && npm test` (Vitest, eigener Job ohne Python und Datenbank)
- QA: `ruff check .` (ganzes Repo, wie die CI) und `ruff format --check backend packages/spanisch/tools speech`, `cd backend && mypy apps config` (mypy 2.5.0, ruff 0.17.7: feste Versionen, lokal wie in der CI), `pip-audit` und `npm audit` (getrennte Jobs), Inhalts-Checker und Neubau, `npm run typecheck`, `npm run check:arch`, `npm run build`
- CodeQL: statische Sicherheitsanalyse für Python, TypeScript und Workflows (auch wöchentlich)
- Dependabot: monatlich ein gebündelter PR je Bereich, keine Major-Sprünge
