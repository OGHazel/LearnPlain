# LearnPlain – Projektregeln

Spanisch-Lern-App für deutschsprachige Lernende. Sprache in Code-Kommentaren, Commits, PRs und Reviews: Deutsch.

## Aufbau
- `backend/`: Django 6 + Django Ninja. Je App MVC-Schichten: `models/`, `schemas/`, `services/`, `controllers/`. Logik gehört in `services/`, Controller bleiben dünn.
- `frontend/`: Next.js 16. `app/` enthält nur Routen; `models/`, `services/`, `controllers/` (Hooks), `views/`. Die Schichtregeln prüft `npm run check:arch`.
- `content/`: Quelldateien (`*.txt`, `*.yaml`) und daraus erzeugte JSON-Dateien. Erzeugtes nie von Hand ändern, sondern `sh content/tools/rebuild_all.sh` ausführen; `python content/tools/check_content.py` muss 0 Fehler melden.
- PostgreSQL 16 ist Datenbank und Cache. Geheimnisse kommen aus Docker Secrets, nie aus Code oder `.env`.

## Regeln
- Testgetrieben: Logik bekommt pytest-Tests in `backend/tests/`, Frontend-Verhalten Vitest-Tests in `frontend/tests/`. Einen Test nie nur anpassen, damit er grün wird.
- Neue Migration: in `backend/tests/test_upgrade.py` einen Release-Stand mit Bestandsdaten ergänzen (alten Stand befüllen, migrieren, prüfen).
- Bewertung von Antworten passiert auf dem Server; Lösungen gehen nie ungeprüft an den Client.
- Jede API-Eingabe hat Typ- und Längengrenzen im Schema. Falsche Eingaben ergeben 4xx, nie 500.
- Keine neuen Abhängigkeiten ohne Begründung.
- `DJANGO_DEBUG=1` ist im Entwicklungsmodus gewollt und kein Finding.
- Commits ohne Co-Author- oder Session-Zeilen.

## Aufgaben und Commits
- Jeder Plan und jede neue Aufgabe bekommt die nächste fortlaufende Aufgabennummer.
- Ein Commit je Aufgabe: `Added Feature <Nr>`. Weitere Arbeit vor dem Review wird in diesen Commit eingearbeitet.
- Nach einem nicht bestandenen Code Review (auch rote CI): genau ein Commit `Changes after CR <Nr>`.
- Vergeben: 1 Windows-Setup (#8) · 2 Täglich lernen (#9) · 3 CI (#10) · 4 Update Next 16/TS 7/Node 24/Python 3.14 (#25) · 5 Einstufung neu, Nachschub, Szenarien, Fortschritt, Sprechen (#27) · 6 Testlücken (#26) · 7 Neustoff spätestens alle 3 Tage, Lektion selbst wählen · nächste: 8

## Prüfungen (laufen in GitHub Actions)
- Tests: `cd backend && python -m pytest -q` (braucht PostgreSQL). Pflicht-Tests: `--strict-markers`, ein übersprungener Test lässt den Lauf scheitern (Backend: conftest, Frontend: `scripts/check-tests.mjs`)
- Upgrade: `cd backend && python -m pytest -q -m migrations` (eigener Job, baut das Schema um)
- Frontend: `cd frontend && npm test` (Vitest, eigener Job ohne Python und Datenbank)
- QA: `ruff check` und `ruff format --check` (backend content/tools speech), `cd backend && mypy apps config`, `pip-audit` und `npm audit` (getrennte Jobs), Inhalts-Checker und Neubau, `npm run typecheck`, `npm run check:arch`, `npm run build`
- CodeQL: statische Sicherheitsanalyse für Python, TypeScript und Workflows
- Dependabot: monatlich ein gebündelter PR je Bereich, keine Major-Sprünge
