# Architektur

Die App folgt durchgehend MVC mit einer zusätzlichen Service-Schicht für die Geschäftslogik.
Backend und Frontend sind gleich gegliedert, damit man sich in beiden sofort zurechtfindet.
Die Regeln werden automatisch geprüft (siehe unten); ein Verstoß lässt die Tests scheitern.

```
            Frontend (Next.js)                         Backend (Django)
  app/          Routen, nur Parameter lesen
  views/        Darstellung (React)          ─┐
  controllers/  Zustand & Abläufe (Hooks)     │ HTTP   controllers/  Endpunkte, dünn
  services/     API-Aufrufe                  ─┴──────▶ schemas/      Ein-/Ausgabeformate
  models/       Datentypen                             services/     Geschäftslogik
                                                       models/       Tabellen
```

## Backend

Jedes Modul unter `backend/apps/` hat dieselben vier Schichten:

| Ordner | Aufgabe | darf benutzen |
|---|---|---|
| `models/` | Tabellen (Django-ORM), keine Logik | nur Django |
| `schemas/` | Ein- und Ausgabeformate der API (Django Ninja) | nichts aus dem Projekt |
| `services/` | Geschäftslogik, Datenbankzugriff, Cache | eigene `models/`; andere Module **nur über deren `services/`** |
| `controllers/` | HTTP-Endpunkte: Anfrage prüfen, Service aufrufen, Schema zurückgeben | `schemas/`, `services/` – **nie** `models/` oder `django.db` |

Daneben pro Modul: `admin.py` (Django-Admin), `management/commands/` (dünne Kommandos,
die nur Services aufrufen) und `migrations/`.

Module:

| Modul | Inhalt |
|---|---|
| `accounts` | Anmeldung, Einladungen und Passwort-Links per SMTP |
| `content` | Inhaltspakete aus `packages/` (Kurs und Lernstapel) prüfen und importieren, Katalog mit Prozess-Cache, Audio-Rendering |
| `learning` | Wiederholungsplan (SM-2, `services/srs.py`) und Lernstände |
| `games` | Spielrunden bauen (`services/round_builder.py`), Sitzungen und Antworten |
| `progress` | Fortschritt pro Cluster; keine eigenen Tabellen, liest über die Services von learning/games |
| `story` | Platzhalter für Kapitel und Dialoge |

`config/api.py` hängt nur die Router der Module ein, `config/settings.py` enthält alle Einstellungen
(u. a. `PLAYABLE_GAMES`).

Warum modulübergreifend nur über Services: So bleiben die Module austauschbar. Wenn eines später
ein eigener Dienst werden soll, ersetzt man seine Service-Funktionen durch HTTP-Aufrufe; der Rest
merkt davon nichts.

## Frontend

| Ordner | Aufgabe | darf importieren |
|---|---|---|
| `models/` | TypeScript-Typen, wie die API sie liefert | nichts |
| `services/` | API-Aufrufe (`http.ts` mit Cookie, CSRF, 401 → Login), Audio | `models`, `services` |
| `controllers/` | React-Hooks mit Zustand und Ablauf, z. B. `usePlay`, `games/useSatzpuzzle` | `models`, `services`, `controllers` |
| `views/` | Komponenten, die nur darstellen und Controller-Funktionen aufrufen | `models`, `controllers`, `views` |
| `app/` | Next.js-Routen: Parameter lesen, View rendern | `views` |

## Automatische Prüfung

```bash
cd backend && pytest tests/test_architecture.py     # Schichtregeln Backend
cd frontend && npm run check:arch                   # Schichtregeln Frontend
```

## Ein neues Spiel hinzufügen

1. Backend: Rundenaufbau in `apps/games/services/round_builder.py` (Funktion für die Items,
   Eintrag in `build`), Spiel-ID in `PLAYABLE_GAMES` (`config/settings.py`).
2. Frontend: Item-Typ in `models/index.ts`, Spiellogik als Hook in `controllers/games/`,
   Darstellung in `views/games/`, Eintrag in `GAMES` (`views/play/PlayView.tsx`).
3. Test in `backend/tests/test_games.py` ergänzen.
