r"""<Cluster>/scenarios.yaml -> scenarios.json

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

Normalisiert = klein, ohne Akzente, ohne Satzzeichen.
Erkennungsmuster gelten für ganze Wörter: der Builder schreibt jedes Muster als
(?<!\w)(?:muster)(?!\w). „no“ passt also nicht auf „bueno“. Wortanfänge mit \w* schreiben
(„reinici\w*“). Die Optionen werden beim Bauen gemischt (fest pro Szenario, damit die
Ausgabe stabil bleibt); im YAML steht die richtige Option der Übersicht halber vorne. Die Wortliste der Einheit
„Wörter“ entsteht automatisch aus dem, was im Szenario wirklich vorkommt (words: wichtige, more: übrige).
Hat das Szenario einen Lesetext (texts.json, kind read), wird er als letzte Einheit „Lesen“ angehängt.
"""

import random
import re
import sys
import unicodedata
import zlib
from functools import lru_cache
from pathlib import Path

from fileio import read_json, read_yaml, write_json  # tools/ liegt beim Aufruf im Suchpfad
from forms import bare, clean, tokens, word_forms


ROOT = Path(__file__).resolve().parent.parent


def norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def split(s, n):
    parts = [p.strip() for p in str(s).split(" | ")]
    if len(parts) > n:
        raise SystemExit(f'zu viele Felder (" | " im Text?): {s}')
    return parts + [""] * (n - len(parts))


def need_code(code, where):
    if not code:
        raise SystemExit(f"Fehlercode fehlt: {where}")
    return code


def rng_for(key):
    return random.Random(zlib.crc32(key.encode("utf-8")))


def word_rx(rx):
    return rf"(?<!\w)(?:{rx})(?!\w)"


def item_choice(s, key):
    t, opts, a, code, why = split(s, 5)
    o = [x.strip() for x in opts.split(" / ")]
    right = o[int(a or 0)]
    rng_for(key).shuffle(o)
    return {"s": t, "o": o, "a": o.index(right), "code": need_code(code, s), "why": why}


def item_type(s):
    t, h, ans, code, rule = split(s, 5)
    return {"s": t, "h": h, "a": [x.strip() for x in ans.split(" / ")], "code": need_code(code, s), "rule": rule}


PUNCT = re.compile(r"^[¿¡\"“(]+|[.,;:!?\"”)…]+$")


def names_until(cl):
    """Eigennamen (texts.json) aller Cluster bis hier: bleiben in den Kacheln großgeschrieben."""
    clusters = [c["id"] for c in read_json(ROOT / "clusters.json")["clusters"]]
    out = set()
    for c in clusters[: clusters.index(cl) + 1]:
        p = ROOT / c / "texts.json"
        if p.exists():
            out |= set(read_json(p).get("names", []))
    return out


def tiles_of(sentence, names):
    """Wie die Satzpuzzle-Spiele: ohne Satzzeichen, erstes Wort klein (außer Namen),
    damit Großschreibung und ¿…? die Lösung nicht verraten."""
    toks = [t for t in (PUNCT.sub("", x) for x in sentence.split()) if t]
    if toks and toks[0] not in names and not toks[0].isupper() and len(toks[0]) > 1:
        toks[0] = toks[0][0].lower() + toks[0][1:]
    return toks


def item_order(s, names):
    t, de, code, tip = split(s, 4)
    end = t.strip()[-1] if t.strip()[-1:] in (".", "?", "!") else ""
    return {"es": t, "w": tiles_of(t, names), "end": end, "de": de, "code": need_code(code, s), "tip": tip}


def step(x, partner, key):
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
                opts.append({"t": t, "fb": fb, "code": need_code(code, o)})
        rng_for(key).shuffle(opts)
        return {"you": "choice", "q": x["choice"], "o": opts, "o_de": bool(x.get("de"))}
    if "type" in x:
        return {
            "you": "type",
            "q": x["type"],
            "acc": [word_rx(r) for r in x.get("acc", [])],
            "model": x["model"],
            "hint": x.get("hint", ""),
        }
    raise ValueError(f"unbekannter Schritt: {x}")


KEY_MIN, KEY_MAX = 8, 14  # Wörter der Einheit „Wörter“


@lru_cache(maxsize=1)
def dictionary():
    """Alle Wörter in Kursreihenfolge mit ihren Formen (Wendungen als ganzer Text)."""
    out = []
    for i, c in enumerate(read_json(ROOT / "clusters.json")["clusters"]):
        p = ROOT / c["id"] / "words.json"
        for w in read_json(p) if p.exists() else []:
            es = clean(w["es"]).lower()
            phrase = " ".join(tokens(bare(es)))
            single = " " not in phrase
            out.append({**w, "at": i, "phrase": "" if single else phrase, "forms_": word_forms(w) if single else set()})
    return out


def words_for(cl, n, texts):
    """Welche Wörter kommen im Szenario wirklich vor? words: die wichtigen für die Einheit „Wörter“ (für dieses
    Szenario ausgezeichnet, sonst aus dem eigenen Cluster), more: alle übrigen Inhaltswörter."""
    limit = [c["id"] for c in read_json(ROOT / "clusters.json")["clusters"]].index(cl)
    toks = tokens(" ".join(texts))
    blob, func = f" {' '.join(toks)} ", set(read_json(ROOT / "glossary.json")["func"])
    pool = [w for w in dictionary() if w["at"] <= limit]
    found = {w["id"]: w for w in pool if w["phrase"] and f" {w['phrase']} " in blob}
    rank = lambda t, w: (t not in tokens(bare(clean(w["es"]).lower())), n not in w["scen"], -w["at"])  # noqa: E731
    for t in dict.fromkeys(toks):
        if t in func:
            continue
        hits = [w for w in pool if t in w["forms_"]]
        if hits:  # gleich geschriebene Einträge zählen nur einmal
            w = min(hits, key=lambda w: rank(t, w))
            found[w["id"]] = w
    tagged = [w for w in found.values() if n in w["scen"]]
    tagged.sort(key=lambda w: (w["kind"] != "core", len(w["scen"]), -w["at"]))
    own = [w for w in found.values() if n not in w["scen"] and w["at"] == limit]
    key = tagged[:KEY_MAX]
    key += own[: max(0, KEY_MIN - len(key))]
    ids = [w["id"] for w in key]
    return {"words": ids, "more": [i for i in found if i not in ids]}


def reading(cl, n):
    """Lesetext des Szenarios (texts.json, kind read) als letzte Einheit. Hinten, damit vorhandene
    Spielstände ihre Stelle behalten; ohne Text bleibt es bei vier Einheiten."""
    p = ROOT / cl / "texts.json"
    texts = read_json(p).get("texts", []) if p.exists() else []
    t = next((x for x in texts if x.get("scen") == n and x.get("kind") == "read"), None)
    if not t:
        return []
    q = [{"q": x["q"], "o": x["o"], "a": x["a"]} for x in t.get("questions", [])]
    item = {"title": t["title"], "text": t["es"], "gloss": t.get("gloss", {}), "q": q}
    return [{"kind": "read", "title": "Lesen", "item": item}]


def build(cl):
    src = read_yaml(ROOT / cl / "scenarios.yaml")
    titles = {
        s["n"]: s["title"]
        for c in read_json(ROOT / "clusters.json")["clusters"]
        if c["id"] == cl
        for s in c["scenarios"]
    }
    names = names_until(cl)
    out = []
    for sc in src["scenarios"]:
        n, partner = sc["n"], sc.get("partner", "")
        if n not in titles:
            raise SystemExit(f"{cl}: Szenario {n} gehört nicht zu diesem Cluster")
        pr = sc.get("practice", {})
        sid = f"{cl}-S{n}"
        practice = {
            "choice": [item_choice(x, f"{sid}-p{i}") for i, x in enumerate(pr.get("choice", []))],
            "type": [item_type(x) for x in pr.get("type", [])],
            "order": [item_order(x, names) for x in pr.get("order", [])],
        }
        role = [step(x, partner, f"{sid}-r{i}") for i, x in enumerate(sc.get("role", []))]
        test = [step(x, partner, f"{sid}-t{i}") for i, x in enumerate(sc.get("test", []))]
        texts = (
            [s.get("es", "") for s in role + test]
            + [s.get("model", "") for s in role + test]
            + [i["s"] for i in practice["choice"] + practice["type"]]
            + [i["es"] for i in practice["order"]]
        )
        last = reading(cl, n)
        read_text = [u["item"]["text"] for u in last]
        out.append(
            {
                "id": f"{cl}-S{n}",
                "n": n,
                "slug": sc["slug"],
                "cluster": cl,
                "title": titles[n],
                "emoji": sc.get("emoji", ""),
                "can": sc["can"],
                "partner": partner,
                "units": [
                    {"kind": "words", "title": "Wörter", **words_for(cl, n, texts + read_text)},
                    {"kind": "practice", "title": sc.get("practice_title", "Sprachmittel"), **practice},
                    {"kind": "role", "title": "Rollenspiel", "test": False, "steps": role},
                    {"kind": "role", "title": "Generalprobe – ohne Hilfen", "test": True, "steps": test},
                ]
                + last,
            }
        )
    write_json(ROOT / cl / "scenarios.json", {"cl": cl, "scenarios": out}, indent=1)
    print(f"{cl}: {len(out)} Szenarien")


if __name__ == "__main__":
    for cl in sys.argv[1:]:
        build(cl)
