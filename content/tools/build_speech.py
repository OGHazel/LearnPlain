"""speech.yaml -> speech.json (Laute und Minimalpaare). Aufruf: python tools/build_speech.py"""

import os

from fileio import read_yaml, write_json  # tools/ liegt beim Aufruf im Suchpfad

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    doc = read_yaml(os.path.join(ROOT, "speech.yaml"))
    pairs = [
        {
            "id": f"P{k + 1}",
            "s": p["s"],
            "a": {"es": p["a"][0], "de": p["a"][1], "e": p["a"][2]},
            "b": {"es": p["b"][0], "de": p["b"][1], "e": p["b"][2]},
        }
        for k, p in enumerate(doc["pairs"])
    ]
    out = {"sounds": doc["sounds"], "pairs": pairs}
    write_json(os.path.join(ROOT, "speech.json"), out, indent=1)
    print(f"Sprechen: {len(doc['sounds'])} Laute, {len(pairs)} Minimalpaare")
