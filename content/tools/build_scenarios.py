"""<Cluster>/scenarios.yaml -> scenarios.json

Aufbau eines Szenarios (YAML):

  - n: 2                      # Nummer aus clusters.json
    slug: cafe
    emoji: "☕"
    can: Ich kann im Café bestellen und bezahlen.
    partner: "🧑‍🍳 Camarero"   # Standard-Sprecher im Rollenspiel
    practice:                 # Sprachmittel, kurze Übungen
      choice:  ["Satz mit ___ | Option / Option | Index | CODE | Erklärung", ...]
      type:    ["Satz mit ___ | Hinweis | Antwort / Variante | CODE | Regel", ...]
      order:   ["Satz in richtiger Reihenfolge | Deutsch | CODE | Tipp", ...]
    role:  [Schritt, ...]     # Rollenspiel mit Hilfen
    test:  [Schritt, ...]     # Generalprobe ohne Auswahl und Tipps

Schritte:
  - say: "Spanisch | Deutsch"            (optional who: anderer Sprecher)
  - choice: Aufgabe auf Deutsch       (de: true, wenn die Optionen deutsch sind)
    o: ["+richtige Antwort", "falsche Antwort | Rückmeldung | CODE", ...]
  - type: Aufgabe auf Deutsch
    acc: [regex, ...]     # alle müssen auf die normalisierte Antwort passen
    model: Musterantwort
    hint: Tipp (nur im Rollenspiel sichtbar)

Normalisiert = klein, ohne Akzente, ohne Satzzeichen. Die Wortliste der Einheit
„Wörter“ entsteht automatisch: Wörter mit diesem Szenario, die im Szenario vorkommen, zuerst.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def split(s, n):
    parts = [p.strip() for p in str(s).split(" | ")]
    return parts + [""] * (n - len(parts))


def item_choice(s):
    t, opts, a, code, why = split(s, 5)
    return {"s": t, "o": [o.strip() for o in opts.split(" / ")], "a": int(a or 0), "code": code, "why": why}


def item_type(s):
    t, h, ans, code, rule = split(s, 5)
    return {"s": t, "h": h, "a": [x.strip() for x in ans.split(" / ")], "code": code, "rule": rule}


def item_order(s):
    t, de, code, tip = split(s, 4)
    return {"w": t.split(), "de": de, "code": code, "tip": tip}


def step(x, partner):
    if "say" in x:
        es, de = split(x["say"], 2)
        return {"who": x.get("who", partner), "es": es, "de": de}
    if "choice" in x:
        opts = []
        for o in x["o"]:
            if o.startswith("+"):
                opts.append({"t": o[1:].strip(), "ok": True})
            else:
                t, fb, code = split(o, 3)
                opts.append({"t": t, "fb": fb, "code": code or "LEX"})
        return {"you": "choice", "q": x["choice"], "o": opts, "o_de": bool(x.get("de"))}
    if "type" in x:
        return {"you": "type", "q": x["type"], "acc": list(x.get("acc", [])), "model": x["model"], "hint": x.get("hint", "")}
    raise ValueError(f"unbekannter Schritt: {x}")


def words_for(cl, n, texts):
    """Wörter dieses Szenarios (aus allen Clustern bis hier), die im Szenario vorkommen, zuerst."""
    clusters = [c["id"] for c in json.load(open(ROOT / "clusters.json", encoding="utf-8"))["clusters"]]
    pool = []
    for c in clusters[: clusters.index(cl) + 1]:
        p = ROOT / c / "words.json"
        if p.exists():
            pool += [w for w in json.load(open(p, encoding="utf-8")) if n in w.get("scen", [])]
    blob = " " + norm(" ".join(texts)) + " "
    def used(w):
        core = norm(re.sub(r"\([^)]*\)", "", w["es"]))
        core = re.sub(r"^(el|la|los|las) ", "", core)
        return f" {core} " in blob
    # zuerst Wörter, die im Szenario vorkommen; davon die spezifischen (wenige Szenarien) vorne
    pool.sort(key=lambda w: (not used(w), len(w.get("scen", [])), w.get("kind") != "core"))
    return [w["id"] for w in pool[:10]]


def build(cl):
    src = yaml.safe_load(open(ROOT / cl / "scenarios.yaml", encoding="utf-8"))
    titles = {s["n"]: s["title"] for c in json.load(open(ROOT / "clusters.json", encoding="utf-8"))["clusters"]
              if c["id"] == cl for s in c["scenarios"]}
    out = []
    for sc in src["scenarios"]:
        n, partner = sc["n"], sc.get("partner", "")
        if n not in titles:
            raise SystemExit(f"{cl}: Szenario {n} gehört nicht zu diesem Cluster")
        pr = sc.get("practice", {})
        practice = {"choice": [item_choice(x) for x in pr.get("choice", [])],
                    "type": [item_type(x) for x in pr.get("type", [])],
                    "order": [item_order(x) for x in pr.get("order", [])]}
        role = [step(x, partner) for x in sc.get("role", [])]
        test = [step(x, partner) for x in sc.get("test", [])]
        texts = [s.get("es", "") for s in role + test] + [s.get("model", "") for s in role + test] + \
                [i["s"] for i in practice["choice"] + practice["type"]] + [" ".join(i["w"]) for i in practice["order"]]
        out.append({
            "id": f"{cl}-S{n}", "n": n, "slug": sc["slug"], "cluster": cl, "title": titles[n],
            "emoji": sc.get("emoji", ""), "can": sc["can"], "partner": partner,
            "units": [
                {"kind": "words", "title": "Wörter", "words": words_for(cl, n, texts)},
                {"kind": "practice", "title": sc.get("practice_title", "Sprachmittel"), **practice},
                {"kind": "role", "title": "Rollenspiel", "test": False, "steps": role},
                {"kind": "role", "title": "Generalprobe – ohne Hilfen", "test": True, "steps": test},
            ],
        })
    json.dump({"cl": cl, "scenarios": out}, open(ROOT / cl / "scenarios.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"{cl}: {len(out)} Szenarien")


if __name__ == "__main__":
    for cl in sys.argv[1:]:
        build(cl)
