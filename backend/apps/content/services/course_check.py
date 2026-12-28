"""Prüft einen Kurs, bevor der Import etwas ändert. Fremde Kurse dürfen kaputt sein; die Meldung nennt dann Datei,
Eintrag und Grund. Geprüft wird, was der Import selbst braucht: Aufbau, Pflichtfelder, Längen und doppelte IDs.
Ob eine Lektion inhaltlich stimmt, prüft der Kurs selbst (z. B. packages/spanisch/tools/check_content.py)."""

import json
import re
from pathlib import Path

from ..models import Cluster, GameSlot, GameType, Lesson, Puzzle, Scenario, Text, Word

FOLDER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")  # Cluster-IDs sind Ordnernamen
TYPES: dict[type, str] = {
    str: "ein Text",
    list: "eine Liste",
    dict: "ein Objekt",
    int: "eine Zahl",
    bool: "true oder false",
}

Spec = tuple[dict[str, type], dict[str, type]]
# Pflicht- und Wahlfelder je Eintrag. Wo das Modell ein gleichnamiges Feld hat, gilt auch dessen Länge.
WORD: Spec = (
    {"id": str, "es": str, "wt": str},
    {"de": list, "ex": list, "scen": list, "kind": str, "ff": str, "mn": str},
)
TEXT: Spec = ({"id": str}, {"kind": str, "title": str, "scen": int})
PUZZLE: Spec = ({"id": str, "scen": int, "es": str, "de": str}, {"traps": list})
LESSON: Spec = ({"id": str, "title": str}, {"kind": str, "block": int})
SCENARIO: Spec = ({"id": str, "title": str}, {})
CLUSTER: Spec = (
    {"id": str, "level": str, "title": str},
    {"half": str, "blocks": list, "scenarios": list, "newWords": int},
)
GAME: Spec = ({"id": str, "name": str, "skill": str, "input": str, "auto": bool, "levels": list, "params": dict}, {})
SLOT: Spec = ({"game": str, "focus": str, "tiers": list}, {"params": dict, "pool": dict})


class ImportError_(Exception):
    pass


def read(path: Path):
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except FileNotFoundError:
        raise ImportError_(f"Datei fehlt: {path}") from None
    except UnicodeDecodeError:
        raise ImportError_(f"{path}: bitte als UTF-8 speichern") from None
    except json.JSONDecodeError as ex:
        raise ImportError_(f"{path}: kein gültiges JSON, Zeile {ex.lineno} ({ex.msg})") from None
    if "\\u0000" in raw:
        raise ImportError_(f"{path}: Eintrag mit Nullzeichen (\\u0000), das kann die Datenbank nicht speichern")
    return data


def _entries(path: Path, key: str | None) -> list:
    """Die Einträge einer Datei: Liste unter key, ohne key die Datei selbst."""
    data = read(path)
    if key is not None:
        if not isinstance(data, dict) or key not in data:
            raise ImportError_(f"{path}: „{key}“ fehlt")
        data = data[key]
    if not isinstance(data, list):
        raise ImportError_(f"{path}: {f'„{key}“ ' if key else ''}muss eine Liste sein")
    return data


def _fields(path: Path, n: int, entry, spec: Spec, model) -> None:
    where = f"{path}, Eintrag {n}"
    if not isinstance(entry, dict):
        raise ImportError_(f"{where}: muss ein Objekt sein")
    if isinstance(entry.get("id"), str):
        where += f" ({entry['id'][:40]})"
    required, optional = spec
    lengths = {f.name: f.max_length for f in model._meta.fields if getattr(f, "max_length", None)}
    for name, typ in {**required, **optional}.items():
        value = entry.get(name)
        if value is None:
            if name in required:
                raise ImportError_(f"{where}: {name} fehlt")
            continue
        if not isinstance(value, typ) or (typ is int and isinstance(value, bool)):
            raise ImportError_(f"{where}: {name} muss {TYPES[typ]} sein")
        if name in required and value == "":
            raise ImportError_(f"{where}: {name} ist leer")
        if isinstance(value, str) and len(value) > lengths.get(name, len(value)):
            raise ImportError_(f"{where}: {name} ist länger als {lengths[name]} Zeichen")


def _unique(path: Path, entries: list, seen: dict[str, Path]) -> None:
    for n, e in enumerate(entries, 1):
        if e["id"] in seen:
            raise ImportError_(f"{path}, Eintrag {n}: id „{e['id']}“ ist doppelt, schon in {seen[e['id']]}")
        seen[e["id"]] = path


def _file(path: Path, key: str | None, spec: Spec, model, seen: dict[str, Path] | None = None) -> list:
    entries = _entries(path, key)
    for n, e in enumerate(entries, 1):
        _fields(path, n, e, spec, model)
    if seen is not None:
        _unique(path, entries, seen)
    return entries


def check(root: Path) -> None:
    clusters = _file(root / "clusters.json", "clusters", CLUSTER, Cluster, {})
    if not clusters:
        raise ImportError_(f"{root / 'clusters.json'}: „clusters“ ist leer, der Import würde alle Inhalte löschen")
    for n, c in enumerate(clusters, 1):
        if not FOLDER.fullmatch(c["id"]):
            raise ImportError_(f"{root / 'clusters.json'}, Eintrag {n}: id „{c['id']}“ taugt nicht als Ordnername")

    games = {g["id"] for g in _file(root / "games.json", "games", GAME, GameType, {})}
    seen: dict[str, dict[str, Path]] = {k: {} for k in ("words", "texts", "puzzles", "lessons", "scenarios")}
    for c in clusters:
        folder = root / c["id"]
        for name, key, spec, model in (
            ("words", None, WORD, Word),
            ("texts", "texts", TEXT, Text),
            ("puzzles", "items", PUZZLE, Puzzle),
            ("lessons", "lessons", LESSON, Lesson),
            ("scenarios", "scenarios", SCENARIO, Scenario),
        ):
            path = folder / f"{name}.json"
            if path.exists():
                entries = _file(path, key, spec, model, seen[name])
                if name == "words":
                    _words(path, entries)
                elif name == "lessons" and (final := read(path).get("check")):
                    _fields(path, len(entries) + 1, final, LESSON, Lesson)
                    _unique(path, [final], seen[name])
        path = root / "games" / f"{c['id']}.json"
        if path.exists():
            for n, s in enumerate(_file(path, "slots", SLOT, GameSlot), 1):
                if s["game"] not in games:
                    raise ImportError_(f"{path}, Eintrag {n}: Spiel „{s['game']}“ steht nicht in games.json")
    for name, label in (("words", "Wörter"), ("lessons", "Lektionen")):
        if not seen[name]:
            raise ImportError_(f"{root}: keine {label} gefunden ({name}.json in den Cluster-Ordnern)")

    if (root / "placement.json").exists():
        _entries(root / "placement.json", "items")
    if (root / "forms.json").exists():
        _forms(root / "forms.json")


def _words(path: Path, words: list) -> None:
    for n, w in enumerate(words, 1):
        where = f"{path}, Eintrag {n} ({w['id']})"
        ex = w.get("ex")
        if ex and not (len(ex) == 2 and all(isinstance(x, str) for x in ex)):
            raise ImportError_(f"{where}: ex braucht genau zwei Texte, Satz und Übersetzung")
        if not all(isinstance(d, str) for d in w.get("de") or []):
            raise ImportError_(f"{where}: de darf nur Texte enthalten")
        if w["wt"] == "N" and w.get("g", "") not in ("", "m", "f"):
            raise ImportError_(f"{where}: g muss m oder f sein")


def _forms(path: Path) -> None:
    forms = read(path)
    if not isinstance(forms, dict):
        raise ImportError_(f"{path}: muss ein Objekt sein (Wort-ID -> Formen)")
    for wid, f in forms.items():
        if not isinstance(f, dict) or not isinstance(f.get("flat"), list):
            raise ImportError_(f"{path}: „{wid}“ braucht eine Liste „flat“")
