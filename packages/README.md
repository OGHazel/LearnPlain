# Inhaltspakete

Jeder Ordner hier ist ein Paket: Lerninhalte, getrennt vom Code der App. Ein Paket enthält nur Daten. Beim Import
führt die App nichts daraus aus; Werkzeuge wie `spanisch/tools/` startet nur, wer das Paket bearbeitet.

## Steckbrief `paket.toml`

```toml
format = 1                        # Paketformat, das die App versteht
id = "spanisch"                   # Kleinbuchstaben, Ziffern, Bindestriche; danach nie mehr ändern
kind = "course"                   # course = kompletter Kurs
title = "Spanisch für Deutschsprachige (A1–C1)"
version = "1.0.0"                 # Version des Pakets, unabhängig von der App
license = "CC-BY-4.0"             # Kürzel nach spdx.org/licenses
authors = ["OGHazel"]
```

Alle Felder sind Pflicht. Der Import prüft zuerst alles: Steckbrief, Aufbau der Dateien, Pflichtfelder, Längen und doppelte
IDs. Passt etwas nicht, ändert er nichts, nennt Datei, Eintrag und Grund, und
die App läuft mit den bisherigen Inhalten weiter. Der Grund steht in `docker compose logs backend`. Ordner, die mit `.` oder `_` beginnen, ignoriert die App.

## Was heute geht

- **Genau ein Kurs.** Lernpfad und Einstufung laufen über seine Lektionen, deshalb lehnt die App einen zweiten ab.
- **Kurs austauschen:** eigenen Kurs nach dem Aufbau von [spanisch](spanisch/README.md) anlegen und den Ordner `spanisch`
  entfernen. Bewertung, Wortformen und Stimme sind noch auf Spanisch ausgelegt, eine andere Sprache braucht also Code.
- **Lernstand hängt an den IDs** der Wörter und Lektionen. Wer eine ID ändert, setzt den Lernstand dazu zurück.

Einfache Lernstapel zu jedem Thema folgen mit Aufgabe 19, Spiele als Pakete mit Aufgabe 20.

## Einspielen

```bash
docker compose exec backend python manage.py import_content   # oder die App neu starten
```
