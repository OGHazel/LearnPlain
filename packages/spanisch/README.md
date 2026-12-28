# Spanischkurs: Wörter, Texte, Lektionen und Szenarien

Dieses Paket enthält die Lerninhalte getrennt von der App (Paketformat: [../README.md](../README.md), Lizenz: [CC BY 4.0](LICENSE)). Jeder Cluster hat einen eigenen Ordner mit `words.json` und `texts.json`. `A1-K1` ist vollständig ausgearbeitet und dient als Vorlage für alle anderen.

```
packages/spanisch/
  paket.toml           Steckbrief des Pakets
  clusters.json        18 Cluster: Stufe, Blöcke, Szenarien, Ziel-Wortzahl, Reihenfolge
  func_words.json      Funktionswörter je Stufe (gelten als bekannt)
  A1-K1/
    words.json         Wortschatz des Clusters
    texts.json         Lese-, Hör-, Rollenspiel- und Nachsprechtexte
    _build_words.py    (nur Vorlage: so wurde words.json erzeugt)
  tools/check_content.py   Prüfskript
```

Prüfen: `python tools/check_content.py A1-K1` (alle früheren Cluster zählen als bekannt).

## Regeln für den Wortschatz

1. **Ein Cluster = ein Lebensbereich auf einer Stufe.** Wörter kommen in den Cluster, dessen Szenarien sie brauchen. Ein Wort gibt es nur einmal (eindeutige `id`); spätere Cluster benutzen es, legen es aber nicht neu an.
2. **Häufig vor selten.** `kind: "core"` = allgemein häufiges Wort, das in vielen Situationen vorkommt; `kind: "topic"` = Fachwort des Szenarios. Ziel je Cluster: etwa 60–80 % core. Bis Ende A2 sollen die häufigsten ~1.000 Wörter des Spanischen enthalten sein, bis Ende B1 die häufigsten ~2.500. Abgleich später mit einer Frequenzliste (z. B. CORPES XXI der RAE oder Davies, *A Frequency Dictionary of Spanish*).
3. **Menge.** Ziel-Wortzahl steht in `clusters.json` (±20 %). Die App führt höchstens 8 neue Wörter pro Sitzung ein.
4. **Chunks zählen als Einträge.** Feste Wendungen (`¿me pone…?`, `nos vemos`) werden als Ganzes gelernt (`wt: "Chunk"`), lange bevor die Grammatik dahinter dran ist.
5. **Nomen immer mit Artikel**, Genus in `g`. Ausnahme: Monate und Ländernamen (`noart: true` bzw. Großschreibung). Weibliche Personenform in `f` (`el profesor` / `la profesora`).
6. **Verben** mit Typ in `vt`: regelmäßig (leer), `e→ie`, `o→ue`, `e→i`, oder `irr` mit `forms` (mindestens die 6 Präsensformen; spätere Cluster ergänzen weitere Zeiten in ihren Texten über das Glossar oder legen die Formen beim Verb nach).
7. **Beispielsatz** (`ex`) nur mit bekannten Wörtern: aus diesem oder früheren Clustern, Funktionswörtern oder Namen. Das Wort selbst muss darin vorkommen.
8. **Synonyme und Falsche Freunde.** `syn` nennt die Variante (oft Lateinamerika: `el zumo` / `el jugo`); die App führt sie erst ein, wenn das Grundwort sicher sitzt. `ff` erklärt die Falle für Deutschsprachige (`el vaso` ist nicht die Vase).
9. **Eselsbrücke** (`mn`) nur, wenn es eine echte Hürde gibt: abweichendes Genus, Akzent, Kontrast zum Deutschen. Nicht bei jedem Wort.
10. **Variante.** Standard ist Spanisch aus Spanien (es-ES). Lateinamerikanische Formen ab B1 in `syn` oder `var`.
11. **Wiederkehr.** Jedes Wort taucht in mindestens einem Text oder einer Aufgabe seines Clusters auf und in den zwei folgenden Clustern mindestens noch einmal. Das Prüfskript meldet Wörter ohne Text.

## Regeln für Texte

| Art (`kind`) | Zweck | Bekannte Wörter | Länge (Lesetext) |
|---|---|---|---|
| `read` | Lesetext in der Textsorte des Szenarios (Formular, Karte, Chat …) | ≥ 95 %, Rest im `gloss` | A1 25–90 · A2 60–160 · B1 120–260 · B2 200–420 · C1 350–750 Wörter |
| `listen` | Dialog oder Sprachnachricht, wird mit Piper vertont | ≥ 95 %, Rest im `gloss` | – |
| `role` | Rollenspiel: Figur spricht, Lernende antworten (`you: true`) | ≥ 98 % | – |
| `parrot` | 5 Sätze zum Nachsprechen | 100 % | 4–10 Wörter je Satz |

- Jedes Szenario bekommt **genau einen Text jeder Art**. Lese- und Hörtexte haben 3 Verständnisfragen.
- Verständnisfragen sind auf Spanisch, mit deutscher Übersetzung (`qde`), und nutzen nur bekannte Wörter.
- Rollenspiel-Antworten: `q` = Auftrag auf Deutsch, `model` = Musterlösung, `accept` = reguläre Ausdrücke, die eine richtige Antwort enthalten muss (kleingeschrieben, Akzente optional als `[aá]`).
- Sprecher bekommen eine abstrakte Stimme (`f1`, `f2`, `m1`, `m2` …). Welche Piper-Stimme dahinter steht, legt später eine Stimmenliste fest.
- Namen und Orte gehören in `names`; sie zählen nicht als unbekannte Wörter.
- Personen und Schauplätze der Szenarien bleiben über Cluster hinweg gleich (Jonas, Ana, Pablo, Lucía, Café Mercat, Valencia). Die Story-Figuren werden hier nicht benutzt.

## Format

### Wort (`words.json`, Liste)

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `id` | ja | eindeutig, ASCII, ohne Artikel (`cafe_con_leche`) |
| `es` | ja | Spanisch, Nomen mit Artikel |
| `de` | ja | Liste deutscher Bedeutungen |
| `wt` | ja | `N`, `V`, `Adj`, `Adv`, `Chunk`, `Num`, `FW`, `Konj`, `Präp`, `Pron`, `Interj` |
| `g` | bei N | `m` oder `f` |
| `f` | – | weibliche Form (Personen, Adjektive auf -án usw.) |
| `pl` | – | Plural, wenn nicht regelmäßig ableitbar |
| `vt`, `forms` | bei V | Verbtyp und unregelmäßige Formen |
| `lvl`, `cl` | ja | Stufe und Cluster-ID |
| `scen` | ja | Szenario-Nummern aus dem Katalog |
| `kind` | ja | `core` oder `topic` |
| `pcic` | – | PCIC-Themenbereiche 1–20 |
| `ex` | ja | `[Spanisch, Deutsch]` |
| `e` | – | Emoji als Bild |
| `mn`, `ff`, `syn`, `var`, `noart` | – | Eselsbrücke, Falscher Freund, Synonym, Variante, kein Artikel |

### Text (`texts.json`)

```json
{ "cl": "A1-K1", "names": ["Jonas", "Ana"],
  "texts": [
    { "id": "A1-K1-S2-lesen", "scen": 2, "kind": "read", "genre": "Getränkekarte", "title": "…",
      "es": "…", "de": "…", "gloss": {"sin gas": "ohne Kohlensäure"},
      "questions": [{"q": "¿…?", "qde": "…", "o": ["…", "…", "…"], "a": 1}] },
    { "id": "A1-K1-S2-rolle", "scen": 2, "kind": "role", "voices": {"Camarero": "m2"},
      "lines": [ {"who": "Camarero", "es": "…", "de": "…"},
                 {"you": true, "q": "Bestelle …", "model": "…", "accept": ["caf[eé] con leche"]} ] }
  ] }
```

ID-Schema der Texte: `<Cluster>-S<Szenario>-<lesen|hoeren|rolle|papagei>`.

## Ablauf je Cluster (für das Befüllen mit Sonnet)

1. Ordner anlegen, z. B. `A1-K2/`.
2. Auftrag an das Modell (Vorlage unten) mit: diesem README, `clusters.json`, dem fertigen Cluster `A1-K1` und den `words.json` aller früheren Cluster.
3. Ergebnis speichern, `python tools/check_content.py A1-K2` laufen lassen, Fehler zurückgeben, bis 0 Fehler.
4. Stichprobe lesen: 10 Wörter, 2 Texte. Ab B2 zusätzlich Register und Idiomatik prüfen lassen.

### Auftrag (Vorlage)

> Erstelle für den Cluster **<ID>** (Stufe <Stufe>, Szenarien <Nummern und Titel>, Grammatikblöcke <Blöcke>) die Dateien `words.json` und `texts.json` genau im Format und nach den Regeln aus README.md. Orientiere dich an Umfang, Ton und Genauigkeit von A1-K1. Neue Wörter: etwa <Zahl>, davon 60–80 % core. Benutze keine Wörter, die schon in früheren Clustern stehen, als neue Einträge; verwende sie aber in Texten und Beispielsätzen wieder. Texte: je Szenario ein `read`, ein `listen`, ein `role`, ein `parrot`. Nur Wörter aus diesem und früheren Clustern plus Funktionswörter; alles andere ins `gloss`. Grammatik nur bis zum Stand der genannten Blöcke. Gib nur die beiden JSON-Dateien aus.

## Spiele (games.json)

- `tools/make_games_plan.py` erzeugt `games.json`: 12 Spieltypen mit Parametern je Stufe (A1–C1) und die Zuordnung der Spiele zu den Clustern (`plan`), jeweils mit Grammatikfokus, Szenarien und Fallen-Wörtern.
- `tools/build_games.py` baut daraus `games/<Cluster>.json` mit den Inhalten (Wort- bzw. Satz-IDs) je Schwierigkeitsstufe und meldet Lücken.
- Schwierigkeitsstufen innerhalb eines Clusters: 1 = Einstieg (nur neue Wörter, ohne Zeitdruck), 2 = Mix (mit Wiederholung), 3 = Boss (Zeitdruck, Fallen, alles Bekannte).
- Spiele mit `auto: false` (Dialog-Abzweig, Register-Waage, Subjuntivo-Ampel, Stille Post) brauchen eigene Autoreninhalte.

## Satzpuzzles (puzzles.txt)

Eigene Übungssätze für das Satzpuzzle (derzeit B2-K13 bis C1-K18, je 20).
Zeile: `Szenario | Satz es | Satz de | Fallen (kommagetrennt)`, gebaut mit `python tools/build_puzzles.py <Cluster>`.
Der Checker verlangt: alle Wörter und Fallen bekannt, keine Falle im Satz, Länge passend zur Stufe (B2 8–14, C1 10–18 Wörter).
