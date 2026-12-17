# Baut aus games.json + words.json je Cluster die Spiel-Pools (games/<Cluster>.json)
# und meldet, wo Inhalte fehlen.  Aufruf: python tools/build_games.py
import json, os, re, unicodedata

G = json.load(open("games.json", encoding="utf-8"))
CL = [c["id"] for c in json.load(open("clusters.json", encoding="utf-8"))["clusters"]]
LVL = {c["id"]: c["level"] for c in json.load(open("clusters.json", encoding="utf-8"))["clusters"]}
W = {c: json.load(open(f"{c}/words.json", encoding="utf-8")) for c in CL}
T = {c: json.load(open(f"{c}/texts.json", encoding="utf-8")).get("texts", []) for c in CL}
GAME = {g["id"]: g for g in G["games"]}
EL_FEM = {
    "agua",
    "hambre",
    "aula",
    "aguila",
    "alma",
    "arma",
    "area",
    "hacha",
    "hada",
    "ala",
    "ancla",
    "arte",
    "acta",
    "asma",
}
MIN = {
    "artikel_swipe": 20,
    "ff_falle": 8,
    "ton_memory": 12,
    "satzpuzzle": 20,
    "konj_slot": 20,
    "chunk_domino": 10,
    "diktat_jagd": 20,
    "minimalpaar": 6,
}


def strip(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def toks(s):
    return re.findall(r"[\wáéíóúñü]+", s.lower())


def sentences(c):
    out = [(w["id"], w["ex"][0]) for w in W[c] if w.get("ex")]
    if os.path.exists(f"{c}/puzzles.json"):
        out += [(p["id"], p["es"]) for p in json.load(open(f"{c}/puzzles.json", encoding="utf-8"))["items"]]
    for t in T[c]:
        for i, s in enumerate(re.split(r"(?<=[.!?])\s+", t.get("es", ""))):
            if len(toks(s)) >= 3:
                out.append((f"{t['id']}#{i}", s.strip()))
    return out


def pool(game, ws, c, slot):
    lv = LVL[c]
    p = GAME[game]["params"].get(lv, {})
    if game == "artikel_swipe":
        n = [w for w in ws if w["wt"] == "N" and re.match(r"(el|la) ", w["es"])]
        trap = [
            w
            for w in n
            if (w["es"].endswith("a") and w["es"].startswith("el "))
            or (w["es"].endswith("o") and w["es"].startswith("la "))
            or w["es"].endswith("ma")
            or strip(w["es"][3:].split(" ")[0]) in EL_FEM
        ]
        return [w["id"] for w in n], [w["id"] for w in trap]
    if game == "ff_falle":
        return [w["id"] for w in ws if w.get("ff")], []
    if game == "ton_memory":
        return [w["id"] for w in ws if w["wt"] in ("N", "Adj", "V")], []
    if game == "chunk_domino":
        return [w["id"] for w in ws if w["wt"] == "Chunk" and len(toks(w["es"])) >= 2], []
    if game in ("satzpuzzle", "diktat_jagd"):
        lo, hi = p.get("words", [3, 40])
        out = []
        for cc in ws:  # ws hier: Liste von Clustern
            out += [i for i, s in sentences(cc) if lo <= len(toks(s)) <= hi]
        traps = slot.get("traps", [])
        hit = [i for cc in ws for i, s in sentences(cc) if traps and set(traps) & set(toks(s))]
        if os.path.exists(f"{c}/puzzles.json"):  # eigene Puzzles bringen ihre Fallen selbst mit
            hit += [p["id"] for p in json.load(open(f"{c}/puzzles.json", encoding="utf-8"))["items"] if p["traps"]]
        return out, hit
    if game == "konj_slot":
        v = [w["id"] for w in ws if w["wt"] == "V"]
        return v, []
    if game == "minimalpaar":
        # Lautunterscheidung braucht keine gelernten Wörter: immer die ganze Liste
        return ["/".join(pr) for pr in G["minimal_pairs"]], []
    return None, None


def tenses_until(c):
    t = []
    for k in CL[: CL.index(c) + 1]:
        t += G["tenses_from"].get(k, [])
    return t


report = []
os.makedirs("games", exist_ok=True)
for i, c in enumerate(CL):
    prev = [w for k in CL[:i] for w in W[k]]
    own = W[c]
    out = {"cl": c, "level": LVL[c], "slots": []}
    for slot in G["plan"][c]:
        g = slot["game"]
        entry = dict(slot)
        entry["params"] = GAME[g]["params"].get(LVL[c], {})
        if not GAME[g]["auto"]:
            entry["status"] = "Autorenarbeit nötig: " + GAME[g]["source"]
            out["slots"].append(entry)
            report.append((c, g, "—", "Autoreninhalt"))
            continue
        if g in ("satzpuzzle", "diktat_jagd"):
            t1, traps = pool(g, [c], c, slot)
            t3, _ = pool(g, CL[: i + 1], c, slot)
        else:
            t1, traps = pool(g, own, c, slot)
            t3, traps3 = pool(g, prev + own, c, slot)
            if g == "artikel_swipe":
                traps = traps3
        tiers = {"1": t1, "2": t3, "3": traps if (g in ("artikel_swipe",) and traps) else t3}
        if g == "konj_slot":
            entry["tenses"] = tenses_until(c)
            n1 = len(t1) * len(entry["tenses"])
            n3 = len(t3) * len(entry["tenses"])
        else:
            n1, n3 = len(t1), len(t3)
        if g == "satzpuzzle" and slot.get("traps"):
            entry["trap_sentences"] = traps
        entry["pool"] = tiers  # immer alle drei Pools, die App wählt per tiers
        warn = []
        if 1 in slot["tiers"] and n1 < MIN[g]:
            warn.append(f"Stufe 1 nur {n1}")
        if n3 < MIN[g]:
            warn.append(f"gesamt nur {n3}")
        if g == "satzpuzzle" and slot.get("traps") and len(traps) < 5:
            warn.append(f"nur {len(traps)} Sätze mit Fallen")
        entry["warn"] = warn
        out["slots"].append(entry)
        report.append((c, g, f"{n1}/{n3}", "; ".join(warn) or "ok"))
    json.dump(out, open(f"games/{c}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in report:
    print(f"{r[0]:7} {r[1]:15} {r[2]:>10}  {r[3]}")
