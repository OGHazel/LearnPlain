#!/usr/bin/env python3
"""Baut content/forms.json: alle Formen je Wort (Konjugation, Plural, Femininum), damit die App
im Vokabelheft auch nach „tengo“ oder „mesas“ suchen kann. Dazu content/conj.json: Konjugationstabelle
je Verb (Zeit -> sechs Personen) für die Konjugations-Slotmaschine.

  python tools/build_forms.py            # schreibt forms.json
  python tools/build_forms.py --stdout   # nur ausgeben (für Tests)
"""

import json
import os
import sys

from forms import conj_table, word_forms
from fileio import read_json, write_json  # tools/ liegt beim Aufruf im Suchpfad

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _words():
    for c in read_json(os.path.join(ROOT, "clusters.json"))["clusters"]:
        path = os.path.join(ROOT, c["id"], "words.json")
        if os.path.exists(path):
            yield from read_json(path)


def build() -> dict:
    return {w["id"]: sorted(word_forms(w)) for w in _words()}


def build_conj() -> dict:
    out = {}
    for w in _words():
        t = conj_table(w) if w["wt"] == "V" else None
        if t:
            out[w["id"]] = t
    return out


if __name__ == "__main__":
    data = build()
    if "--stdout" in sys.argv:
        print(json.dumps(data, ensure_ascii=False))
    else:
        write_json(os.path.join(ROOT, "forms.json"), data, compact=True)
        conj = build_conj()
        write_json(os.path.join(ROOT, "conj.json"), conj, compact=True)
        print(f"forms.json: {len(data)} Wörter, {sum(map(len, data.values()))} Formen; conj.json: {len(conj)} Verben")
