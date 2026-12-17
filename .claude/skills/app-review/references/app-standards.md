# App-Standards

Stackneutrale Grundregeln für private Apps. **MUSS** gilt immer, sobald das Thema vorkommt. **SOLL** gilt, solange kein guter Grund dagegen spricht.

## Inhalt

1. Architektur
2. Code
3. Sicherheit
4. Daten
5. Fehler und Logging
6. Schnittstellen
7. Oberfläche
8. Tests
9. Abhängigkeiten und Betrieb
10. Neue App

## 1. Architektur

- SOLL: Oberfläche, Fachlogik und Datenzugriff trennen. Fachlogik ist ohne UI und Datenbank testbar.
- SOLL: Mit einer einzigen Anwendung und einer Datenbank beginnen. Keine Microservices, Queues oder Caches ohne konkreten Bedarf.
- SOLL: Nach Funktion gliedern (`aufgaben/`, `profil/`), sobald das Projekt wächst.
- SOLL: Erst abstrahieren, wenn derselbe Code zum dritten Mal auftaucht.

## 2. Code

- MUSS: Formatter und Linter des Projekts einhalten.
- SOLL: Sprechende Namen, kurze Funktionen mit einer Aufgabe, frühe Rückgaben statt tiefer Verschachtelung.
- SOLL: Typen nutzen, wo die Sprache sie bietet.
- SOLL: Kommentare erklären das Warum, nicht das Was.
- SOLL: Kein toter oder auskommentierter Code.

## 3. Sicherheit

- MUSS: Keine Passwörter, Tokens oder API-Keys in Code, Git, Logs oder Frontend. Geheimnisse liegen in Umgebungsvariablen oder im Secret-Store; `.env` steht in `.gitignore`, `.env.example` enthält nur Platzhalter.
- MUSS: Eingaben auf dem Server prüfen. Prüfung im Client dient nur dem Komfort.
- MUSS: Datenbankabfragen parametrisieren, Ausgaben kontextgerecht escapen, Shell-Befehle nie aus Eingaben zusammensetzen.
- MUSS: Anmeldung und Zugriffsrechte bei jedem geschützten Zugriff auf dem Server prüfen, auch ob der Datensatz der Person gehört.
- MUSS: Bewährte Auth-Bibliothek oder Anbieter nutzen. Passwörter nur mit Argon2id, scrypt oder bcrypt speichern. Keine eigene Kryptografie.
- MUSS: Außerhalb von localhost nur HTTPS. Sitzungs-Cookies mit `HttpOnly`, `Secure` und `SameSite`; bei Cookie-Anmeldung CSRF-Schutz.
- MUSS: Bei Uploads Größe und Typ begrenzen, Dateinamen selbst vergeben und Dateien nicht ausführbar ablegen.
- SOLL: Anmeldung und teure Endpunkte gegen zu viele Anfragen begrenzen.
- SOLL: Lokale Dienste an `127.0.0.1` binden, nicht an `0.0.0.0`.

## 4. Daten

- MUSS: Schemaänderungen als versionierte Migration, nicht von Hand.
- MUSS: Vor einer Migration auf echten Daten ein Backup anlegen, das sich nachweislich wiederherstellen lässt.
- MUSS: Zusammengehörige Schreibvorgänge in einer Transaktion ausführen.
- MUSS: Geldbeträge als Ganzzahl in der kleinsten Einheit oder als Dezimaltyp speichern, nie als Float.
- SOLL: Regeln auch in der Datenbank absichern (`NOT NULL`, `UNIQUE`, Fremdschlüssel).
- SOLL: Zeitpunkte in UTC speichern und lokal anzeigen. Reine Kalendertage bleiben Datum ohne Uhrzeit.
- SOLL: Keine Abfragen in Schleifen; Listen begrenzen oder seitenweise laden.
- SOLL: Nur nötige personenbezogene Daten speichern, mit Möglichkeit zu Export und Löschung. Bei Apps für andere Personen die DSGVO-Pflichten gesondert klären.

## 5. Fehler und Logging

- MUSS: Fehler nie still verschlucken. Behandeln oder mit Kontext weitergeben.
- MUSS: Nutzer sehen eine verständliche Meldung, technische Details stehen nur im Log.
- MUSS: Keine Geheimnisse und keine unnötigen personenbezogenen Daten loggen.
- SOLL: Externe Aufrufe mit Timeout versehen. Wiederholen nur begrenzt und nur, wenn die Aktion doppelt ausgeführt werden darf.

## 6. Schnittstellen

- SOLL: Passende HTTP-Methoden und Statuscodes sowie ein einheitliches Fehlerformat verwenden.
- SOLL: `GET` ändert keine Daten.
- SOLL: Bestehende Clients nicht brechen. Felder ergänzen statt umbenennen.

## 7. Oberfläche

- MUSS: Lade-, Leer-, Fehler- und Erfolgszustand berücksichtigen.
- MUSS: Vor unwiderruflichem Löschen nachfragen oder Rückgängig anbieten.
- MUSS: Per Tastatur bedienbar, Fokus sichtbar, Felder beschriftet, Bilder mit passendem Alternativtext.
- SOLL: Ab 360 px Breite nutzbar, Textkontrast mindestens 4,5:1, Information nicht nur durch Farbe vermitteln.
- SOLL: Doppeltes Absenden verhindern und Eingaben nach Fehlern erhalten.
- SOLL: Vorhandene Komponenten, Farben und Abstände wiederverwenden.

## 8. Tests

- MUSS: Jeder behobene Logikfehler bekommt einen Regressionstest.
- MUSS: Tests laufen unabhängig voneinander und nie gegen echte Daten oder Dienste.
- SOLL: Verhalten testen, nicht interne Umsetzung.
- SOLL: Viele schnelle Logiktests, einige Integrationstests, wenige End-to-End-Tests für die wichtigsten Wege.
- SOLL: Zeit, Zufall und Netzwerk in Tests kontrollierbar machen.

## 9. Abhängigkeiten und Betrieb

- MUSS: Lockfile einchecken.
- SOLL: Vor neuen Paketen prüfen: Reicht die Standardbibliothek? Ist das Paket gepflegt? Passt die Lizenz?
- SOLL: Regelmäßig auf bekannte Lücken prüfen, zum Beispiel mit `npm audit` oder `pip-audit`.
- SOLL: Konfiguration vom Code trennen und beim Start auf fehlende Werte prüfen.
- SOLL: Kleine Commits mit klarer Aussage. Vor jedem Deployment den Rückweg kennen.

## 10. Neue App

1. Zweck, Nutzer und die kleinste nützliche Version in wenigen Sätzen festhalten.
2. Einen verbreiteten Stack wählen, den der Nutzer kennt oder leicht betreiben kann. Für kleine Apps reicht oft SQLite.
3. Grundgerüst anlegen: `README.md` (Zweck, Start, Test), `.gitignore`, Formatter, Linter und Test-Werkzeug; bei Bedarf `.env.example`.
4. Zuerst einen durchgehenden Weg von der Oberfläche bis zur Speicherung bauen, danach erweitern.
5. Start und Tests mit je einem Befehl ermöglichen.
