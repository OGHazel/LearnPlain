#!/usr/bin/env python3
"""Baut content/forms.json: je Wort die Tabelle seiner Formen (Zeiten und Personen, Mehrzahl, vier Adjektivformen)
und die flache Liste für Suche, Antippen und Bewertung („tengo“ -> tener).

  python tools/build_forms.py            # schreibt forms.json
  python tools/build_forms.py --stdout   # nur ausgeben (für Tests)
"""

import json
import os
import sys

from fileio import read_json, read_yaml, write_json  # tools/ liegt beim Aufruf im Suchpfad
from forms import Phrases, phrase_forms, word_forms, word_table

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def all_words() -> list[dict]:
    out = []
    for c in read_json(os.path.join(ROOT, "clusters.json"))["clusters"]:
        path = os.path.join(ROOT, c["id"], "words.json")
        if os.path.exists(path):
            out += read_json(path)
    return out


def build() -> dict:
    words = all_words()
    rules = Phrases(read_yaml(os.path.join(ROOT, "wendungen.yaml")), words)
    unknown = sorted((set(rules.patterns) | rules.third) - {w["id"] for w in words})
    if unknown:
        raise SystemExit(f"wendungen.yaml: unbekannte Wort-IDs {unknown}")
    out = {}
    for w in words:
        out[w["id"]] = {"flat": sorted(word_forms(w) | phrase_forms(w, rules))}
        tab = word_table(w, rules)
        if tab:
            out[w["id"]]["table"] = tab
    return out


if __name__ == "__main__":
    data = build()
    if "--stdout" in sys.argv:
        print(json.dumps(data, ensure_ascii=False))
    else:
        write_json(os.path.join(ROOT, "forms.json"), data, compact=True)
        print(f"forms.json: {len(data)} Wörter, {sum(len(x['flat']) for x in data.values())} Formen")
