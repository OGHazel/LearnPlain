# Lernapp Spanisch

Lokale Lernapp (A1–C1) für einen Lerner bzw. eine Handvoll Nutzer auf einem PC.

## Aufbau

```
frontend  Next.js     Port 3000 (APP_PORT), einziger Einstieg. Leitet /api, /audio, /admin an Django
                      weiter (alles ein Origin). Den Aussprache-Dienst erreicht nur das Backend.
backend   Django      Modularer Monolith mit Django Ninja (API) und Django-Admin.
                      Jedes Modul in models/ schemas/ services/ controllers/ gegliedert.
  apps/speech         Weiterleitung an den Aussprache-Dienst: nur mit Login, Aufnahmen bis 2 MB
  apps/accounts       Konten: ein Admin, Lernende nur per Admin/Datenbank, Einladung per SMTP
  apps/content        Inhalte (Import aus packages/), Prozess-Cache, Audio-Rendering
  apps/learning       Wiederholungsplan (vereinfachtes SM-2, später gegen FSRS tauschbar)
  apps/games          Spielrunden aus den vorberechneten Pools, Sitzungen, Versuche
  apps/progress       Fortschritt pro Cluster (gecacht in Postgres)
  apps/story          Platzhalter für Kapitel und Dialoge
speech    FastAPI     Ausspracheprüfung mit wav2vec2 auf der GPU (pron_server.py)
db        PostgreSQL  Daten und Cache-Tabelle (Django DatabaseCache)
packages/             Inhaltspakete, je Ordner eins (siehe packages/README.md)
  spanisch            der Kurs: Quelle der Wahrheit für alle Inhalte
audio/                vorgerenderte Audiodateien (Opus), werden nicht eingecheckt
voices/               Piper-Stimmen (.onnx), werden nicht eingecheckt
```

Cache in drei Stufen: Inhalte im Prozessspeicher (ungültig nach jedem Import), Fortschritt
und Audio-Version in der Postgres-Cache-Tabelle, Audio als fertige Dateien auf der Platte.

Schichten, Regeln und "neues Spiel hinzufügen": siehe [ARCHITECTURE.md](ARCHITECTURE.md).

## Start

Voraussetzung: Git und Docker mit Compose (Windows: Docker Desktop mit WSL2). Eine Grafikkarte
braucht die App nicht.

Linux / macOS:
```bash
sh scripts/setup-secrets.sh   # legt secrets/ und .env an (keine Passwörter in der .env)
docker compose up -d --build
docker compose logs backend | grep -A2 Einladungslink
```

Windows: Den Projektordner nicht in OneDrive (auch nicht auf dem Desktop, wenn OneDrive ihn sichert)
ablegen, sondern zum Beispiel unter `C:\dev\LearnPlain`. Sonst landen `secrets/` und rund 20.000 Audiodateien in der Cloud.
Der erste Build dauert je nach Rechner und Leitung 10 Minuten und mehr, spätere kommen aus dem Cache.

Windows (PowerShell im Projektordner, nur Docker Desktop nötig; das Skript läuft in einem
kurzlebigen Container und schreibt nach `secrets/` und `.env` im Projektordner):
```powershell
docker run --rm -it -v "${PWD}:/app" -w /app python:3.13-slim sh -c "tr -d '\r' < scripts/setup-secrets.sh > /tmp/s.sh && PROJECT_DIR=/app sh /tmp/s.sh"
docker compose up -d --build
docker compose logs backend | Select-String -Context 0,2 Einladungslink
```

Das startet Datenbank, Backend und Frontend. Den Einladungslink öffnen und dort das
Admin-Passwort festlegen (mindestens 10 Zeichen). Danach mit `APP_USER` (Standard `admin`) anmelden: http://localhost:3000, Admin unter /admin/.
Der Link gilt 1 Stunde und nur einmal; solange kein Passwort gesetzt ist, steht nach jedem
Neustart ein frischer Link im Log. Neuer Link, falls nötig:
`docker compose exec backend python manage.py ensure_user --link`

### Geheimnisse und Passwörter

- **Benutzerpasswörter** stehen nirgends im Klartext. PostgreSQL speichert sie nur als
  Argon2-Hash (`argon2id`). Ältere PBKDF2-Hashes werden beim nächsten Login automatisch umgestellt.
- **Admin-Konto**: wird beim ersten Start ohne Passwort angelegt. Das Passwort setzt der Admin
  selbst über den Einmal-Link aus dem Log. In der `.env` steht kein Passwort.
- **DB-Passwort, Django Secret Key, SMTP-Passwort**: liegen als Docker Secrets in `secrets/`.
  Der Ordner ist nur für den Besitzer lesbar und steht nicht im Git. Im Container erscheinen sie
  unter `/run/secrets/`, nicht als Umgebungsvariable (also auch nicht in `docker inspect`).
  `setup-secrets.sh` erzeugt zufällige Werte und fragt das SMTP-Passwort verdeckt ab.
- Im Betrieb (`DJANGO_DEBUG=0`) startet das Backend nur, wenn Secret Key und DB-Passwort als
  Secret vorhanden sind; es gibt keinen stillen Rückfall auf Standardwerte. Ohne Angabe ist
  `DJANGO_DEBUG` an (Entwicklung).
- **Login-Sperre:** nach 5 falschen Passwörtern ist der Benutzername 15 Minuten gesperrt.
- **Links für Admin-Konten** gelten 1 Stunde, Einladungen für Lernende 7 Tage.
- **Bestehende Installation umstellen:** `sh scripts/setup-secrets.sh` übernimmt DB-Passwort,
  Secret Key und SMTP-Passwort aus der alten `.env` nach `secrets/` (die vorhandene Datenbank
  kennt nur das alte Passwort) und löscht sie zusammen mit `APP_PASSWORD` aus der `.env`.
  Das bestehende Admin-Konto behält sein Passwort.
- DB-Passwort später ändern: in Postgres `ALTER USER lernapp PASSWORD '…'` und denselben Wert
  in `secrets/postgres_password` schreiben, dann `docker compose up -d`.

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

Es gibt keine Selbstregistrierung. Das Admin-Konto entsteht beim ersten Start (ohne Passwort,
siehe oben). Lernende legt nur der Admin an, auf zwei Wegen:

- **Admin-Oberfläche** (`/admin/` → Benutzer → Hinzufügen): Benutzername, E-Mail, Haken
  „Einladung per E-Mail senden“. Das Konto hat zunächst kein Passwort; die Person setzt es über
  den Link (7 Tage gültig, nur einmal benutzbar, mindestens 10 Zeichen). Die Aktion
  „Einladung / Passwort-Link senden“ in der Benutzerliste schickt bei Bedarf einen neuen Link,
  z. B. bei vergessenem Passwort.
- **Datenbank / Kommandozeile:**
  `docker compose exec backend python manage.py create_learner anna --email anna@example.org --invite`
  (oder mit `--set-password`: fragt das Passwort verdeckt ab, ohne Mail).

SMTP kommt aus der `.env` (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`,
`EMAIL_USE_TLS`/`EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`, dazu `APP_BASE_URL` für die Links), das
Passwort aus `secrets/email_host_password`.
Ohne SMTP zeigt der Admin den Link direkt an, zum Weitergeben von Hand.
Lernende sehen den Admin-Bereich nicht und kommen dort auch nicht hinein.

## Inhalte ändern

```bash
# Wörter bauen, Formen für die Suche, Lektionen und Szenarien bauen, prüfen, Spiel-Pools neu berechnen
python packages/spanisch/tools/build_words.py A1-K2
python packages/spanisch/tools/build_forms.py          # forms.json: „tengo“ findet tener
python packages/spanisch/tools/build_lessons.py        # <Cluster>/lessons.yaml und placement.yaml -> JSON
python packages/spanisch/tools/build_scenarios.py A1-K1
python packages/spanisch/tools/check_content.py
python packages/spanisch/tools/build_games.py
# in die Datenbank übernehmen
docker compose exec backend python manage.py import_content
```

Lektionen stehen in `packages/spanisch/<Cluster>/lessons.yaml`: Theorie als einfaches Markdown (**fett**,
*kursiv*, Tabellen, `> Kontrast`), dazu Aufgaben (choice, type, order, mixed, read, write),
Regelkarten (srs) und die Wörter, die die Lektion einführt. Der Checker lässt nur Wörter zu, die bis
zu diesem Cluster bekannt sind oder in der Lektion selbst eingeführt werden.

## Update auf eine neue Version

Bei Änderungen am Datenmodell vorher ein Backup ziehen:

```bash
docker compose exec db pg_dump -U lernapp lernapp > backup.sql
git pull
docker compose up -d --build          # Migrationen und Inhalte laufen beim Start
```

Zurück: `main` des alten Stands auschecken, neu bauen und das Backup einspielen
(`docker compose exec -T db psql -U lernapp lernapp < backup.sql` in eine leere Datenbank).

Bis 1.0.1 lagen die Inhalte in `content/`. Bleibt der Ordner nach dem Update leer oder mit `__pycache__` zurück, kann er weg.

## Audio (einmal vorab rendern)

Gerendert werden Wörter, Beispielsätze, Puzzles, alle spanischen Sätze aus Lektionen und Szenarien (Lücken mit
Lösung) und jede Wortform daraus und aus den Beispielsätzen fürs Antippen, zusammen rund 20.000 Clips. Ohne Clips liest die Browserstimme vor.
Die App muss laufen (Abschnitt Start), denn die Zuordnung Text zu Clip steht in der Datenbank.

Zwei Engines stehen zur Wahl, beide laufen auf der CPU. Es gilt immer die Stimme des letzten Laufs:

| | Kokoro | Piper |
|---|---|---|
| Klang | natürlicher | einfacher |
| Tempo | langsamer, komplett mehrere Stunden | schneller |
| Vorbereitung | Container bauen, Modell lädt von selbst | Stimme von Hand nach `voices/` legen |
| Spanische Stimmen | `ef_dora` (weiblich, Standard), `em_alex`, `em_santa` (männlich) | z. B. `es_ES-davefx-medium` |

### Kokoro

Läuft in einem eigenen Render-Container mit Python 3.12, weil kokoro kein Python 3.14 unterstützt.
Die Befehle sind in PowerShell und in der Linux-/macOS-Shell gleich:

```bash
# 1. Container bauen (einmalig und nach Updates; lädt PyTorch)
docker compose --profile kokoro build kokoro

# 2. Modell laden (~330 MB, bleibt im Volume hfcache) und Stimme anhören: 10 Sätze, mit em_alex und em_santa wiederholen
docker compose --profile kokoro run --rm kokoro python manage.py render_audio --engine kokoro --voice ef_dora --only sentence --limit 10

# 3. Tempo messen: 20.000 geteilt durch die Clips/s ergibt die Laufzeit in Sekunden
docker compose --profile kokoro run --rm kokoro python manage.py render_audio --engine kokoro --voice ef_dora --workers 2 --limit 200

# 4. Alles rendern
docker compose --profile kokoro run --rm kokoro python manage.py render_audio --engine kokoro --voice ef_dora --workers 2
```

Danach die App im Browser mit Strg+F5 neu laden. Die fertigen Dateien liegen in `audio/`.

`--workers` startet mehrere Prozesse, die sich die Warteschlange und die CPU-Kerne teilen. Zwei passen in die 8 GB,
die Docker Desktop auf einem Rechner mit 16 GB üblicherweise bekommt. Mehr sind schneller, brauchen aber Speicher:

| Speicher für Docker | `--workers` |
|---|---|
| 8 GB | 2 |
| 10 GB | 3 |
| 12 GB und mehr | 4 |

Was Docker hat, zeigt `docker info --format "{{.NCPU}} {{.MemTotal}}"`; unter Windows ändert man es in
`%UserProfile%\.wslconfig` (`[wsl2]`, `memory=10GB`), danach `wsl --shutdown`. Meldet der Lauf „Arbeitsprozess
abgestürzt“, war es meist zu wenig Speicher: mit weniger Prozessen neu starten.

### Piper

Piper steht unter GPL und ist deshalb nicht im normalen Image. Einmal mit Piper bauen (nach jedem Update wieder):

```bash
docker compose build --build-arg WITH_PIPER=1 backend
docker compose up -d
```

Die Dateien `.onnx` und `.onnx.json` der Stimme (Beispiel `es_ES-davefx-medium`) von
huggingface.co/rhasspy/piper-voices herunterladen und in `voices/` legen. Dann:

```bash
docker compose exec backend python manage.py render_audio --engine piper --voice es_ES-davefx-medium --workers 4
```

### Gilt für beide

- Der Dateiname ist ein Hash aus Engine, Stimme und Text: Ein zweiter Lauf rendert nur, was fehlt.
- Nach einem Abbruch (Fehler, Strg+C) sind die fertigen Clips schon zugeordnet; derselbe Befehl macht weiter.
- Texte, an denen die Stimme scheitert, überspringt der Lauf und nennt sie am Ende.
- Der Fortschritt erscheint bei großen Läufen alle 200 Clips; bei den langen Sätzen dauert das einige Minuten.
- Nützlich: `--only word` (Arten: word, example, puzzle, sentence, form), `--limit 50`, `--engine dummy` (Testtöne ohne Stimmen).
- Das Sprechtempo regelt der Browser (`playbackRate`), es gibt pro Text nur eine Datei.

## Entwicklung ohne Docker

```bash
# Postgres lokal (Datenbank/Benutzer lernapp), dann:
cd backend && pip install -r requirements-dev.txt
python manage.py migrate && python manage.py createcachetable
python manage.py import_content && python manage.py ensure_user   # gibt den Admin-Link aus
python manage.py runserver 8000
cd ../frontend && npm install && npm run dev          # http://localhost:3000
python ../speech/pron_server.py --port 8001           # optional, braucht PyTorch;
                                                      # Backend dann mit SPEECH_URL=http://localhost:8001
```

Tests: `cd backend && pytest` (braucht Postgres; legt eine eigene Testdatenbank an),
Schichtregeln im Frontend: `cd frontend && npm run check:arch`.

## Stand

Täglich lernen wie im Prototyp: „Heute“ mit Tagesplan und Wochenziel, Tagessitzung (Aufwärmen, Neu, Üben,
Anwenden, Nachprüfung) mit den 7 Lektionen für A1, Vokabeln getrennt nach Erkennen und Sagen, Vokabelheft
mit Suche nach Formen. Bewertet wird auf dem Server, jede Antwort ist sofort gespeichert.

- **Einstufung im Schnelldurchlauf:** 15 über den Kurs verteilte Lektionen, bis zu drei Fragen je Lektion. Erkannt ab zwei richtigen; „Weiß ich nicht“ oder zweimal hintereinander falsch beendet die Lektion.
  Lektionen ohne Frage bekommen einen Einstiegs-Check, wenn sie dran sind (4 von 5 = überspringen).
  Der Test lässt sich unter „Fortschritt“ mit allen offenen Fragen wiederholen.
- **Wörter:** Vokabelheft mit Wortkarte (alle Zeiten und Personen, Mehrzahl, Adjektivformen, gebeugte Wendungen).
  Angetippte Wörter kommen als schwache Wörter hinein, selbst richtig geschriebene als geübte.
  Die Tagessitzung wiederholt höchstens 12 davon. Wie viele wirklich empfohlen sind, zeigt der Wortgarten unter „Wörter“;
  dort übst du den Rest in Runden zu 20.
- **Frei lernen:** unter „Wörter“ alle Wörter des Kurses entdecken, Verbformen je Zeit trainieren und Lernstapel zu
  beliebigen Themen üben. Eigene Stapel: [packages/README.md](packages/README.md).
- **Version:** steht unter „Fortschritt“ und auf der Anmeldeseite, mit Datum des Inhaltsimports. Änderungen: `CHANGELOG.md`.
- **Tempo:** spätestens alle 3 Tage eine neue Lektion, auch bei vielen fälligen Karten. Offene Lektionen
  lassen sich auf dem Weg selbst wählen („Jetzt lernen“, zusätzlich zur Tagessitzung).
- **Nachschub:** Ein Fehler beim Wiederholen lädt 5 Aufgaben zur selben Lektion nach; ab 3 falschen
  bietet die App an, die Lektion als nächste Tageslektion zu wiederholen.
- **Szenarien:** alle 62 spielbar (Wörter, Sprachmittel, Rollenspiel, Generalprobe ohne Hilfen), mit
  Wort-Bereitschaft und „Erst Wörter üben“. Laufendes Szenario als zweiter Knopf auf „Heute“.
- **Fortschritt:** Kann-Sätze, Spickzettel (vom Setzling zum Baum, einzeln üben oder nochmal lernen), Gedächtnis-Stufen,
  Baustellen mit 5-Minuten-Reparatur (ab 80 % abgehakt),
  Laut-Baustellen, Tempo-Runde (45 s), Zeitraffer des echten Planers (rechnet auf einer Kopie).
- **Sprechen:** Nachsprechen, Minimalpaar-Duell, Wort sagen, Rollenspiel per Stimme. Mit Aussprache-Dienst
  bewertet der Server die Aufnahme; ohne ihn hilft die Spracherkennung des Browsers, ohne Mikrofon
  gibt es ein Diktat. Schalter auf „Heute“.

Freies Üben (über „Weg“): Artikel-Swipe, False-Friend-Falle, Satzpuzzle (alle drei Stufen).
Neue Spiele: Anleitung in [ARCHITECTURE.md](ARCHITECTURE.md).

## Lizenz und Mitmachen

- Code: [MIT](LICENSE). Forken, ändern und weitergeben ist erlaubt.
- Spanischkurs in `packages/spanisch`: [CC BY 4.0](packages/spanisch/LICENSE), also frei nutzbar mit Nennung von „OGHazel, LearnPlain“.
  Er ist größtenteils mit KI-Hilfe entstanden und nicht von Muttersprachlern lektoriert. Fehler gefunden? Bitte melden.
- Fremde Bestandteile: [DRITTLIZENZEN.md](DRITTLIZENZEN.md). Mitmachen: [CONTRIBUTING.md](CONTRIBUTING.md).
