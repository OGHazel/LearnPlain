# Baut aus games.json + words.json je Cluster die Spiel-Pools (games/<Cluster>.json)
# und meldet, wo Inhalte fehlen.  Aufruf: python tools/build_games.py
import os, re, unicodedata
from fileio import read_json, read_yaml, write_json  # tools/ liegt beim Aufruf im Suchpfad

G = read_json("games.json")
CL = [c["id"] for c in read_json("clusters.json")["clusters"]]
LVL = {c["id"]: c["level"] for c in read_json("clusters.json")["clusters"]}
W = {c: read_json(f"{c}/words.json") for c in CL}
T = {c: read_json(f"{c}/texts.json").get("texts", []) for c in CL}
GAME = {g["id"]: g for g in G["games"]}
CONJ = read_json("conj.json") if os.path.exists("conj.json") else {}
PAIRS = read_json("speech.json")["pairs"] if os.path.exists("speech.json") else []
SCEN = {c: {sc["n"]: sc["id"] for sc in read_json(f"{c}/scenarios.json")["scenarios"]} for c in CL if os.path.exists(f"{c}/scenarios.json")}
# Spiele mit eigener Inhaltsdatei: Cluster -> Einträge; die ID bekommt ein Kürzel je Spiel
OWN = {"register_waage": ("register.yaml", "RG"), "subj_ampel": ("subjuntivo.yaml", "SJ"), "stille_post": ("reported.yaml", "RP")}
OWN_ITEMS = {}
for g, (fname, short) in OWN.items():
    src = read_yaml(fname) if os.path.exists(fname) else {}
    OWN_ITEMS[g] = {c: {f"{c}-{short}{k + 1}": it for k, it in enumerate(src.get(c) or [])} for c in CL}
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
    "dialog_abzweig": 1,
    "register_waage": 12,
    "subj_ampel": 15,
    "stille_post": 10,
}


def strip(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def toks(s):
    return re.findall(r"[\wáéíóúñü]+", s.lower())


def sentences(c):
    out = [(w["id"], w["ex"][0]) for w in W[c] if w.get("ex")]
    if os.path.exists(f"{c}/puzzles.json"):
        out += [(p["id"], p["es"]) for p in read_json(f"{c}/puzzles.json")["items"]]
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
            hit += [p["id"] for p in read_json(f"{c}/puzzles.json")["items"] if p["traps"]]
        return out, hit
    if game == "konj_slot":  # nur Verben mit sicherer Konjugationstabelle (tools/forms.py: conj_table)
        v = [w["id"] for w in ws if w["wt"] == "V" and w["id"] in CONJ]
        return v, []
    if game == "minimalpaar":
        # Lautunterscheidung braucht keine gelernten Wörter: immer die ganze Liste aus speech.yaml
        return [f"{pr['a']['es']}/{pr['b']['es']}" for pr in PAIRS], []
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
        if g == "dialog_abzweig":  # Rollenspiele der Szenarien; Stufe 2/3 auch frühere Szenarien
            own_sc = [SCEN[c][n] for n in slot.get("scen", []) if n in SCEN.get(c, {})]
            older = [SCEN[k][n] for k in CL[:i] for s2 in G["plan"][k] if s2["game"] == g for n in s2.get("scen", []) if n in SCEN.get(k, {})]
            entry["pool"] = {"1": own_sc, "2": older + own_sc, "3": older + own_sc}
            entry["warn"] = [] if own_sc else ["keine Szenarien"]
            out["slots"].append(entry)
            report.append((c, g, f"{len(own_sc)}/{len(older) + len(own_sc)}", "; ".join(entry["warn"]) or "ok"))
            continue
        if g in OWN:  # eigene Inhaltsdatei: Stufe 1 der Cluster, Stufe 2/3 alles bisher
            own_it = OWN_ITEMS[g][c]
            older_it = {k: v for cc in CL[:i] for k, v in OWN_ITEMS[g][cc].items()}
            entry["items"] = {**older_it, **own_it}
            entry["pool"] = {"1": list(own_it), "2": list(older_it) + list(own_it), "3": list(older_it) + list(own_it)}
            entry["warn"] = [f"nur {len(own_it)} Einträge"] if len(own_it) < MIN[g] else []
            out["slots"].append(entry)
            report.append((c, g, f"{len(own_it)}/{len(entry['items'])}", "; ".join(entry["warn"]) or "ok"))
            continue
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
            entry["tenses_new"] = G["tenses_from"].get(c, [])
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
    write_json(f"games/{c}.json", out, indent=1)
for r in report:
    print(f"{r[0]:7} {r[1]:15} {r[2]:>10}  {r[3]}")
