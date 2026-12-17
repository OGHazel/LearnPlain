#!/usr/bin/env python3
"""Baut CLUSTER/words.json aus CLUSTER/words.txt (kompakte Zeilen).
Zeile:  es | de1 ; de2 | Art | Szenarien | Beispiel es | Beispiel de | Optionen...
Art: N V Adj Adv Ch(=Chunk) Num Pr(=Präp) Kj(=Konj) Pn(=Pron) Int(=Interj) FW
Optionen (durch | getrennt): t (=topic) | pl=.. | f=.. | g=f | vt=e→ie | fm=a,b,c | e=🙂 | mn=.. | ff=.. | syn=.. | id=.. | na (ohne Artikel)
Nomen: Genus kommt aus dem Artikel (el/la)."""

import sys, os, re, json, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WT = {
    "N": "N",
    "V": "V",
    "Adj": "Adj",
    "Adv": "Adv",
    "Ch": "Chunk",
    "Num": "Num",
    "Pr": "Präp",
    "Kj": "Konj",
    "Pn": "Pron",
    "Int": "Interj",
    "FW": "FW",
}


def slug(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"^(el|la|los|las) ", "", s)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


cid = sys.argv[1]
cl = next(c for c in json.load(open(os.path.join(ROOT, "clusters.json")))["clusters"] if c["id"] == cid)
# bereits vergebene ids/Einträge aus anderen Clustern
used_ids, used_es = set(), set()
for c in json.load(open(os.path.join(ROOT, "clusters.json")))["clusters"]:
    if c["id"] == cid:
        continue
    f = os.path.join(ROOT, c["id"], "words.json")
    if os.path.exists(f):
        for w in json.load(open(f, encoding="utf-8")):
            used_ids.add(w["id"])
            used_es.add((w["es"].lower(), w["wt"]))
out, bad, skipped = [], 0, []

for n, line in enumerate(open(os.path.join(ROOT, cid, "words.txt"), encoding="utf-8"), 1):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    p = [x.strip() for x in line.split("|")]
    if len(p) < 6 or p[2] not in WT:
        print(f"Zeile {n}: Format falsch: {line[:70]}")
        bad += 1
        continue
    es, de, wt, sc, ex1, ex2, *opts = p
    w = {"id": None, "es": es, "de": [x.strip() for x in de.split(";")], "wt": WT[wt]}
    o = {}
    flags = set()
    for x in opts:
        if "=" in x:
            k, v = x.split("=", 1)
            o[k.strip()] = v.strip()
        elif x:
            flags.add(x)
    if wt == "N":
        a = es.split(" ")[0].lower()
        if a in ("el", "la"):
            w["g"] = o.pop("g", "m" if a == "el" else "f")
        elif "g" in o:
            w["g"] = o.pop("g")
    for k in ("f", "pl", "vt"):
        if k in o:
            w[k] = o[k]
    if (
        wt == "N"
        and "pl" not in w
        and es.split(" ")[0].lower() in ("el", "la")
        and " " not in es.strip().split(" ", 1)[-1].strip()
    ):
        b = es.split(" ", 1)[1]
        for suf, rep in (
            ("ión", "iones"),
            ("ón", "ones"),
            ("án", "anes"),
            ("én", "enes"),
            ("ín", "ines"),
            ("z", "ces"),
            ("ás", "ases"),
            ("és", "eses"),
        ):
            if b.endswith(suf):
                w["pl"] = "los " + b[: -len(suf)] + rep if es.startswith("el") else "las " + b[: -len(suf)] + rep
                break
    if "fm" in o:
        w["forms"] = [x.strip() for x in o["fm"].split(",")]
    if "na" in flags:
        w["noart"] = True
    w["id"] = o.get("id") or slug(es)
    w.update(
        {
            "lvl": cl["level"],
            "cl": cid,
            "scen": [int(x) for x in sc.split(",")],
            "kind": "topic" if "t" in flags else "core",
            "pcic": [],
            "ex": [ex1, ex2],
        }
    )
    for k in ("e", "mn", "ff", "syn"):
        if k in o:
            w[k] = o[k]
    if (w["es"].lower(), w["wt"]) in used_es:
        skipped.append(w["es"])
        continue
    if w["id"] in used_ids:
        w["id"] += "_" + cid.split("-")[1].lower()
    if any(x["id"] == w["id"] for x in out):
        w["id"] += "_b"
    out.append(w)
json.dump(out, open(os.path.join(ROOT, cid, "words.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if skipped:
    print("übersprungen (schon in früherem Cluster):", ", ".join(skipped))
print(cid, len(out), "Einträge", "(Formatfehler: %d)" % bad if bad else "")
