"""func_words_de.yaml -> glossary.json (deutsche Bedeutungen der Funktionswörter für „Wort antippen“).
Aufruf: python tools/build_glossary.py"""

import os

from fileio import read_lines, write_json  # tools/ liegt beim Aufruf im Suchpfad

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # Zeilen „wort: Bedeutung; Bedeutung“ selbst lesen: ein YAML-Parser machte aus „no“ ein False
    func = {}
    for line in read_lines(os.path.join(ROOT, "func_words_de.yaml")):
        if line.strip() and not line.startswith("#"):
            w, de = line.split(":", 1)
            func[w.strip()] = [m.strip() for m in de.split(";")]
    write_json(os.path.join(ROOT, "glossary.json"), {"func": func}, indent=1)
    print(f"Glossar: {len(func)} Funktionswörter")
