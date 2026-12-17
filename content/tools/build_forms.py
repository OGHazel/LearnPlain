#!/usr/bin/env python3
"""Baut content/forms.json: alle Formen je Wort (Konjugation, Plural, Femininum), damit die App
im Vokabelheft auch nach „tengo“ oder „mesas“ suchen kann.

  python tools/build_forms.py            # schreibt forms.json
  python tools/build_forms.py --stdout   # nur ausgeben (für Tests)
"""

import json
import os
import sys

from forms import word_forms
from fileio import read_json, write_json  # tools/ liegt beim Aufruf im Suchpfad

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build() -> dict:
    out = {}
    for c in read_json(os.path.join(ROOT, "clusters.json"))["clusters"]:
        path = os.path.join(ROOT, c["id"], "words.json")
        if os.path.exists(path):
            for w in read_json(path):
                out[w["id"]] = sorted(word_forms(w))
    return out


if __name__ == "__main__":
    data = build()
    if "--stdout" in sys.argv:
        print(json.dumps(data, ensure_ascii=False))
    else:
        write_json(os.path.join(ROOT, "forms.json"), data, compact=True)
        print(f"forms.json: {len(data)} Wörter, {sum(map(len, data.values()))} Formen")
