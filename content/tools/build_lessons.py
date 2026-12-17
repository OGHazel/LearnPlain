#!/usr/bin/env python3
"""Baut Lektionen und Einstufung aus YAML.

  python tools/build_lessons.py              # alle Cluster mit lessons.yaml und placement.yaml
  python tools/build_lessons.py A1-K1        # nur ein Cluster: A1-K1/lessons.yaml -> lessons.json
  python tools/build_lessons.py --placement  # nur placement.yaml -> placement.json

Die Theorie ist einfaches Markdown: Absätze, **fett**, *kursiv*, Tabellen (| a | b |) und
Kontrast-Kästen (> …). Sie wird hier in Blöcke zerlegt, damit die App nie HTML rendern muss.
"""

import json
import os
import re
import sys

import yaml

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INLINE = re.compile(r"\*\*(.+?)\*\*|\*(.+?)\*")


def inline(text):
    """'a **b** *c*' -> [["", "a "], ["b", "b"], ["", " "], ["i", "c"]]"""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append(["", text[pos : m.start()]])
        out.append(["b", m.group(1)] if m.group(1) is not None else ["i", m.group(2)])
        pos = m.end()
    if pos < len(text):
        out.append(["", text[pos:]])
    return out


def cells(line):
    return [inline(c.strip()) if c.strip() else [] for c in line.strip().strip("|").split("|")]


def theory_blocks(md):
    blocks = []
    for chunk in re.split(r"\n\s*\n", md.strip()):
        lines = [x for x in chunk.strip().split("\n") if x.strip()]
        if not lines:
            continue
        if lines[0].lstrip().startswith("|"):
            body = [x for x in lines[1:] if not re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", x)]
            blocks.append({"t": "table", "head": cells(lines[0]), "rows": [cells(x) for x in body]})
        elif lines[0].startswith(">"):
            blocks.append({"t": "note", "c": inline(" ".join(x.lstrip("> ").strip() for x in lines))})
        else:
            blocks.append({"t": "p", "c": inline(" ".join(x.strip() for x in lines))})
    return blocks


def clusters():
    return [c["id"] for c in json.load(open(os.path.join(ROOT, "clusters.json"), encoding="utf-8"))["clusters"]]


def build_cluster(cl):
    src = os.path.join(ROOT, cl, "lessons.yaml")
    doc = yaml.safe_load(open(src, encoding="utf-8")) or {}
    out = {"cl": cl, "lessons": []}
    for L in doc.get("lessons", []):
        out["lessons"].append({**L, "cluster": cl, "theory": theory_blocks(L.get("theory", ""))})
    if doc.get("check"):
        out["check"] = {**doc["check"], "cluster": cl}
    json.dump(out, open(os.path.join(ROOT, cl, "lessons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{cl}: {len(out['lessons'])} Lektionen" + (" + Nachprüfung" if "check" in out else ""))


def build_placement():
    src = os.path.join(ROOT, "placement.yaml")
    doc = yaml.safe_load(open(src, encoding="utf-8"))
    per = {}
    for it in doc["items"]:  # stabile IDs je Lektion: L01-1, L01-2 …
        per[it["lesson"]] = per.get(it["lesson"], 0) + 1
        it["id"] = f"{it['lesson']}-{per[it['lesson']]}"
    json.dump(doc, open(os.path.join(ROOT, "placement.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Einstufung: {len(doc['items'])} Fragen")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--placement" in args or not args:
        build_placement()
    for cl in [a for a in args if not a.startswith("--")] or ([] if args else clusters()):
        if os.path.exists(os.path.join(ROOT, cl, "lessons.yaml")):
            build_cluster(cl)
