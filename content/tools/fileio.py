"""Dateien lesen und schreiben, immer mit „with“: Dateien werden sofort geschlossen.
Vorher öffneten die Werkzeuge mit json.load(open(...)) und schlossen nie (Tausende ResourceWarnings)."""

import json

import yaml


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj, indent=1, compact=False):
    """compact: ohne Leerzeichen und Einrückung (große Dateien wie forms.json)."""
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=indent)


def read_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_lines(path):
    """Zeilen mit Zeilenende, wie beim Iterieren über eine Datei."""
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines(keepends=True)
