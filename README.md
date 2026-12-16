# Lernapp Spanisch

Lokale Lernapp (A1–C1) für einen Lerner bzw. eine Handvoll Nutzer auf einem PC.

## Aufbau

```
frontend  Next.js     Port 3000, einziger Einstieg. Leitet /api, /audio, /admin an Django,
                      /speech an den Aussprache-Dienst weiter (alles ein Origin).
backend   Django      Modularer Monolith mit Django Ninja (API) und Django-Admin.
                      Jedes Modul in models/ schemas/ services/ controllers/ gegliedert.
  apps/accounts       Konten: ein Admin, Lernende nur per Admin/Datenbank, Einladung per SMTP
  apps/content        Inhalte (Import aus content/), Prozess-Cache, Audio-Rendering
  apps/learning       Wiederholungsplan (vereinfachtes SM-2, später gegen FSRS tauschbar)
  apps/games          Spielrunden aus den vorberechneten Pools, Sitzungen, Versuche
  apps/progress       Fortschritt pro Cluster (gecacht in Postgres)
  apps/story          Platzhalter für Kapitel und Dialoge
speech    FastAPI     Ausspracheprüfung mit wav2vec2 auf der GPU (pron_server.py)
db        PostgreSQL  Daten und Cache-Tabelle (Django DatabaseCache)
content/              Quelle der Wahrheit für alle Inhalte (JSON, siehe content/README.md)
audio/                vorgerenderte Audiodateien (Opus), werden nicht eingecheckt
voices/               Piper-Stimmen (.onnx), werden nicht eingecheckt
```

Cache in drei Stufen: Inhalte im Prozessspeicher (ungültig nach jedem Import), Fortschritt
und Audio-Version in der Postgres-Cache-Tabelle, Audio als fertige Dateien auf der Platte.

Schichten, Regeln und "neues Spiel hinzufügen": siehe [ARCHITECTURE.md](ARCHITECTURE.md).

## Start

Voraussetzung: Git und Docker mit Compose (Windows: Docker Desktop mit WSL2). Eine Grafikkarte
braucht die App nicht.

```bash
cp .env.example .env        # Passwörter und Secret Key setzen
docker compose up -d --build
```

Das startet Datenbank, Backend und Frontend. Dann http://localhost:3000 öffnen und mit
`APP_USER` / `APP_PASSWORD` aus der `.env` anmelden. Derselbe Benutzer kommt in den Admin:
http://localhost:3000/admin/

Beim Start des Backends laufen automatisch: Migrationen, Cache-Tabelle, Inhaltsimport,
Admin-Konto anlegen.

### Aussprache-Dienst (optional)

Der Dienst für Ausspracheprüfung und Spracherkennung startet nur auf Wunsch:

```bash
# auf jedem Rechner (CPU)
docker compose --profile speech up -d --build
# mit NVIDIA-Karte (Treiber + NVIDIA Container Toolkit nötig)
docker compose -f docker-compose.yml -f docker-compose.gpu.yml --profile speech up -d --build
```

Beim ersten Aufruf lädt er die Modelle (etwa 1,5–2 GB) in das Volume `hfcache`.
Auf der CPU dauert eine Prüfung grob eine Sekunde pro Satz, auf der GPU deutlich weniger.

## Konten

Es gibt keine Selbstregistrierung. Das Admin-Konto entsteht beim Start aus `APP_USER` /
`APP_PASSWORD`. Lernende legt nur der Admin an, auf zwei Wegen:

- **Admin-Oberfläche** (`/admin/` → Benutzer → Hinzufügen): Benutzername, E-Mail, Haken
  „Einladung per E-Mail senden“. Das Konto hat zunächst kein Passwort; die Person setzt es über
  den Link (7 Tage gültig, nur einmal benutzbar, mindestens 10 Zeichen). Die Aktion
  „Einladung / Passwort-Link senden“ in der Benutzerliste schickt bei Bedarf einen neuen Link,
  z. B. bei vergessenem Passwort.
- **Datenbank / Kommandozeile:**
  `docker compose exec backend python manage.py create_learner anna --email anna@example.org --invite`
  (oder mit `--password …` direkt ohne Mail).

SMTP kommt aus der `.env` (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`EMAIL_USE_TLS`/`EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`, dazu `APP_BASE_URL` für die Links).
Ohne SMTP zeigt der Admin den Link direkt an, zum Weitergeben von Hand.
Lernende sehen den Admin-Bereich nicht und kommen dort auch nicht hinein.

## Inhalte ändern

```bash
# im content-Ordner: Wörter bauen, prüfen, Spiel-Pools neu berechnen
python content/tools/build_words.py A1-K2
python content/tools/check_content.py
python content/tools/build_games.py
# in die Datenbank übernehmen
docker compose exec backend python manage.py import_content
```

## Audio (einmal vorab rendern)

Piper-Stimme herunterladen (Beispiel es_ES-davefx-medium, Dateien `.onnx` und `.onnx.json`
von huggingface.co/rhasspy/piper-voices) und in `voices/` legen. Dann:

```bash
docker compose exec backend python manage.py render_audio
```

Rendert Wörter, Beispielsätze und Puzzles in einem Rutsch (grob 20–40 Minuten für ~11.000 Clips).
Der Dateiname ist ein Hash aus Engine, Stimme und Text; ein zweiter Lauf rendert nur Neues.
Nützlich: `--only word`, `--limit 50`, `--engine dummy` (Testtöne ohne Stimmen).
Kokoro ist vorbereitet (`--engine kokoro`), braucht aber `pip install kokoro soundfile` im Backend.
Das Sprechtempo der Diktat-Jagd regelt der Browser (`playbackRate`), es gibt pro Satz nur eine Datei.

## Entwicklung ohne Docker

```bash
# Postgres lokal (Datenbank/Benutzer lernapp), dann:
cd backend && pip install -r requirements.txt
python manage.py migrate && python manage.py createcachetable
python manage.py import_content && APP_USER=ich APP_PASSWORD=... python manage.py ensure_user
python manage.py runserver 8000
cd ../frontend && npm install && npm run dev          # http://localhost:3000
python ../speech/pron_server.py --port 8001           # optional, braucht PyTorch
```

Tests: `cd backend && pytest` (braucht Postgres; legt eine eigene Testdatenbank an),
Schichtregeln im Frontend: `cd frontend && npm run check:arch`.

## Stand

Spielbar: Artikel-Swipe, False-Friend-Falle, Satzpuzzle (alle drei Stufen).
Neue Spiele: Anleitung in [ARCHITECTURE.md](ARCHITECTURE.md).
