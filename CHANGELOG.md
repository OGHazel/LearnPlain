# Versionen

Zählweise: `Hauptversion.Aufgabe.Korrektur`. Eine neue Aufgabe erhöht die mittlere Zahl (1.1.0), Korrekturen
nach Review oder Fehlern die letzte (1.0.1). Die Version steht in der App unter „Fortschritt“ und auf der
Anmeldeseite. Neue Version zuoberst.

## 1.2.1 – 2026-12-28

Korrekturen nach dem Review von Aufgabe 19:
- Lückentext im Stapel: Fast richtig zählt nicht mehr als richtig, sondern gibt einen zweiten Versuch. „Hypotonie“ ging
  vorher als Tippfehler für „Hypertonie“ durch
- Ein zu langer Titel oder ein Nullzeichen im Steckbrief eines Stapels hält den übrigen Import nicht mehr auf
- Nach einer Stapelrunde stehen fällige und neue Karten getrennt da statt zusammen unter „Heute noch dran“
- Stapel zählen nicht mehr in die Trefferquote unter „Fortschritt“
- Paketdateien dürfen als „UTF-8 mit BOM“ gespeichert sein, wie es manche Windows-Programme tun

## 1.2.0 – 2026-12-28

Frei lernen, unter „Wörter“ gibt es jetzt vier Bereiche:
- **Entdecken:** alle Wörter des Kurses nach Niveau, Thema und Wortart stöbern, bis zu 20 merken oder gleich lernen
- **Formen:** Verbformen je Zeit trainieren, mit den eigenen oder allen Verben. Jede Kombination aus Verb und Zeit wächst
  vom Setzling zum Baum
- **Stapel:** Karten zu beliebigen Themen als Inhaltspaket (Frage und Antwort, Lückentext, Auswahl). Vorlage in
  `packages/_vorlage`, Aufbau in `packages/README.md`. Ein kaputter Stapel hält weder den Kurs noch andere Stapel auf
- „Heute“ weist auf fällige Formen und Karten hin; die Tagessitzung bleibt unverändert
- Datenbank-Backups (`*.sql`, `*.dump`) ignoriert Git jetzt

## 1.1.1 – 2026-12-28

Korrekturen nach dem Review von Aufgabe 18:
- Der Import prüft einen Kurs vollständig, bevor er etwas ändert, und nennt bei Fehlern Datei, Eintrag und Grund.
  Ein leerer Kurs löscht die Inhalte nicht mehr
- Der Hinweis auf den Kokoro-Container funktioniert auch mit alter `.env`
- Nicht speicherbare Zeichen in Eingaben (z. B. im Login) ergeben eine saubere Ablehnung statt eines Serverfehlers

## 1.1.0 – 2026-12-28

- Offen: Code unter MIT, Spanischkurs unter CC BY 4.0, dazu CONTRIBUTING.md und eine Liste der Fremdlizenzen
- Inhalte sind Pakete: Der Kurs liegt in `packages/spanisch`, `packages/README.md` beschreibt das Format. Kaputte Pakete
  meldet der Import mit Datei und Grund, die bisherigen Inhalte bleiben
- Kokoro ist die Standardstimme. Piper (GPL) ist nur noch auf Wunsch im Image, siehe README, Abschnitt Audio
- Aufgeräumt: keine Test-Pakete mehr im Image, Mailversand im neuen Django-Format, Cache-Schlüssel ohne Sonderzeichen

## 1.0.1 – 2026-12-27

Korrekturen nach dem Review von Aufgabe 14:
- Eine Wortrunde (oder ein Szenario) beendet den Lerntag nicht mehr, die Tageslektion bleibt erreichbar
- Angetippte und am selben Tag wiederholte Wörter lassen den Abstand nicht mehr davonlaufen; er wächst
  anteilig zur vergangenen Zeit
- Fortgesetzte Sitzungen fragen heute schon geübte Wörter nicht noch einmal ab
- Lädt der Wortgarten oder eine Wortkarte nicht, bleibt die Wortliste stehen
- „Heute“, „Wörter“ und „Fortschritt“ nennen dieselben Zahlen
- Baustellen lassen sich abhaken: ab 80 % richtig bei der Reparatur
- Spickzettel wachsen vom Setzling zum Baum und lassen sich einzeln üben oder nochmal lernen
- Eigennamen landen nicht mehr als Vokabeln im Heft

## 1.0.0 – 2026-12-27

Erste gezählte Version, enthält die Aufgaben 1 bis 15 und 17 sowie den Zwischenstand der Minispiele (16).

Neu mit Aufgabe 14:
- Wortkarte: alle Zeiten und Personen, Mehrzahl, vier Adjektivformen, gebeugte Wendungen
- Formenverzeichnis neu: über 1.000 erfundene Formen entfernt, jedes Wort aus Texten und Aufgaben steht im Wörterbuch
- Angetippte Wörter kommen als schwache Wörter ins Vokabelheft, selbst richtig geschriebene als geübte
- Szenarien zählen alle Wörter, die wirklich vorkommen
- Wortgarten: Die Tagessitzung nimmt höchstens 12 Wörter; alle empfohlenen stehen unter „Wörter“ und lassen sich dort
  in Runden üben. Viele Wörter halten neue Lektionen nicht mehr auf
- Versionsanzeige mit Datum des letzten Inhaltsimports
