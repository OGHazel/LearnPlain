# Inhaltspakete

Jeder Ordner hier ist ein Paket: Lerninhalte, getrennt vom Code der App. Ein Paket enthält nur Daten. Beim Import
führt die App nichts daraus aus; Werkzeuge wie `spanisch/tools/` startet nur, wer das Paket bearbeitet.

## Steckbrief `paket.toml`

```toml
format = 1                        # Paketformat, das die App versteht
id = "spanisch"                   # Kleinbuchstaben, Ziffern, Bindestriche; danach nie mehr ändern
kind = "course"                   # course = kompletter Kurs, deck = Lernstapel
title = "Spanisch für Deutschsprachige (A1–C1)"
version = "1.0.0"                 # Version des Pakets, unabhängig von der App
license = "CC-BY-4.0"             # Kürzel nach spdx.org/licenses
authors = ["OGHazel"]
```

Alle Felder sind Pflicht. Der Import prüft zuerst alles: Steckbrief, Aufbau der Dateien, Pflichtfelder, Längen und doppelte
IDs. Passt am Kurs etwas nicht, ändert er nichts, und die App läuft mit den bisherigen Inhalten weiter. Ein kaputter
Stapel wird übersprungen und behält seinen alten Stand, alles andere kommt trotzdem rein. Datei, Eintrag und Grund stehen
in `docker compose logs backend`, bei Stapeln für Admins auch unter „Wörter → Stapel“. Ordner, die mit `.` oder `_`
beginnen, ignoriert die App.

## Lernstapel (`kind = "deck"`)

Karten zu einem beliebigen Thema, ganz ohne Code:

1. `packages/_vorlage` kopieren und umbenennen, zum Beispiel in `packages/anatomie` (ohne Unterstrich am Anfang)
2. In `paket.toml` mindestens `id`, `title` und `authors` anpassen
3. Karten in `karten.toml` eintragen, dann einspielen (siehe unten)

```toml
[[cards]]
id = "herz-kammern"                      # nie mehr ändern, daran hängt der Lernstand
type = "qa"
q = "Wie viele Kammern hat das Herz?"
a = "Vier"
why = "Zwei Vorhöfe, zwei Hauptkammern." # freiwillig, erscheint nach der Antwort
source = "Skript Anatomie, S. 12"        # Pflicht: Woher weißt du das?
```

| `type` | Ablauf | Besonderheit |
|---|---|---|
| `qa` | Antwort aufdecken, selbst einschätzen | |
| `cloze` | Lücke ausfüllen | `q` enthält genau einmal `___`; `a` darf eine Liste richtiger Antworten sein. Tippfehler in Wörtern ab 5 Buchstaben sind erlaubt, Zahlen müssen stimmen |
| `choice` | Eine Antwort wählen | `wrong` ist eine Liste mit 1 bis 5 falschen Antworten |

Texte haben höchstens 1000 Zeichen, ein Stapel höchstens 5000 Karten. Eine Runde bringt zuerst Fälliges, dann bis zu
10 neue Karten. Verschwindet ein Stapel, bleibt der Lernstand gespeichert und ist wieder da, sobald der Stapel zurück ist.

## Was heute geht

- **Genau ein Kurs.** Lernpfad und Einstufung laufen über seine Lektionen, deshalb lehnt die App einen zweiten ab.
- **Kurs austauschen:** eigenen Kurs nach dem Aufbau von [spanisch](spanisch/README.md) anlegen und den Ordner `spanisch`
  entfernen. Bewertung, Wortformen und Stimme sind noch auf Spanisch ausgelegt, eine andere Sprache braucht also Code.
- **Lernstand hängt an den IDs** der Wörter und Lektionen. Wer eine ID ändert, setzt den Lernstand dazu zurück.

- **Beliebig viele Lernstapel** neben dem Kurs.

Spiele als Pakete folgen mit Aufgabe 20.

## Einspielen

```bash
docker compose exec backend python manage.py import_content   # oder die App neu starten
```
