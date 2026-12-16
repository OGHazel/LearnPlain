#!/usr/bin/env python3
"""
Prüft die Inhaltsdateien der Spanisch-App (Wörter und Texte je Cluster).

  python tools/check_content.py              # alle Cluster
  python tools/check_content.py A1-K1        # nur ein Cluster (frühere zählen als bekannt)
  python tools/check_content.py --strict     # Warnungen zählen als Fehler

Fehler  = muss behoben werden (Exit-Code 1).
Warnung = ansehen; oft gewollt (z. B. ein Wort aus dem Glossar).
"""
import json, os, re, sys, unicodedata
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = ["A1", "A2", "B1", "B2", "C1"]
WT = {"N", "V", "Adj", "Adv", "Chunk", "Num", "FW", "Konj", "Präp", "Pron", "Interj"}
KIND = {"core", "topic"}
# Wörter, die weiblich sind, aber el im Singular nehmen (betontes a/ha am Anfang)
EL_FEM = {"agua", "hambre", "aula", "águila", "alma", "arma", "área", "hacha", "hada", "ala", "ancla", "arte", "acta", "asma", "ama", "ansia", "asta", "aguila", "hampa"}
# Planwerte für Lesetexte (Wörter) je Stufe
READ_LEN = {"A1": (25, 90), "A2": (60, 160), "B1": (120, 260), "B2": (200, 420), "C1": (350, 750)}
COVER = {"read": 0.95, "listen": 0.95, "role": 0.98, "parrot": 1.0}  # Anteil bekannter Wörter (ohne Glossar)
TENSE_LEVEL = {"pres": "A1", "part": "A1", "indef": "A2", "imperf": "A2", "imp": "A2", "fut": "B1", "cond": "B1", "subj": "B1", "subjimp": "B2"}

err, warn = [], []
def E(where, msg): err.append(f"FEHLER  {where}: {msg}")
def W(where, msg): warn.append(f"Warnung {where}: {msg}")

def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)
def tokens(s): return [t.lower() for t in TOKEN.findall(s)]

# ---------------- Formen erzeugen ----------------
END = {
 "ar": {"pres": ["o", "as", "a", "amos", "áis", "an"], "indef": ["é", "aste", "ó", "amos", "asteis", "aron"], "imperf": ["aba", "abas", "aba", "ábamos", "abais", "aban"],
        "subj": ["e", "es", "e", "emos", "éis", "en"], "subjimp": ["ara", "aras", "ara", "áramos", "arais", "aran"], "imp": ["a", "e", "ad", "en"], "part": ["ado", "ando"]},
 "er": {"pres": ["o", "es", "e", "emos", "éis", "en"], "indef": ["í", "iste", "ió", "imos", "isteis", "ieron"], "imperf": ["ía", "ías", "ía", "íamos", "íais", "ían"],
        "subj": ["a", "as", "a", "amos", "áis", "an"], "subjimp": ["iera", "ieras", "iera", "iéramos", "ierais", "ieran"], "imp": ["e", "a", "ed", "an"], "part": ["ido", "iendo"]},
 "ir": {"pres": ["o", "es", "e", "imos", "ís", "en"], "indef": ["í", "iste", "ió", "imos", "isteis", "ieron"], "imperf": ["ía", "ías", "ía", "íamos", "íais", "ían"],
        "subj": ["a", "as", "a", "amos", "áis", "an"], "subjimp": ["iera", "ieras", "iera", "iéramos", "ierais", "ieran"], "imp": ["e", "a", "id", "an"], "part": ["ido", "iendo"]},
}
FUT = ["é", "ás", "á", "emos", "éis", "án"]
COND = ["ía", "ías", "ía", "íamos", "íais", "ían"]

def stem_change(stem, vt):
    m = {"e→ie": ("e", "ie"), "o→ue": ("o", "ue"), "e→i": ("e", "i"), "u→ue": ("u", "ue")}.get(vt)
    if not m: return stem
    i = stem.rfind(m[0])
    return stem if i < 0 else stem[:i] + m[1] + stem[i + 1:]


def orth(stem, e, end):
    """Rechtschreibwechsel vor Endungen mit e/é (-ar) bzw. o/a (-er/-ir)."""
    if end == "ar" and e[:1] in ("e", "é"):
        if stem.endswith("g"): return stem + "u" + e
        if stem.endswith("c"): return stem[:-1] + "qu" + e
        if stem.endswith("z"): return stem[:-1] + "c" + e
        if stem.endswith("gu"): return stem[:-1] + "ü" + e
    if end in ("er", "ir") and e[:1] in ("o", "a", "á"):
        if stem.endswith("g") and not stem.endswith("gu"): return stem[:-1] + "j" + e
        if stem.endswith("gu"): return stem[:-1] + e
        if stem.endswith("c") and len(stem) > 1 and stem[-2] not in "aeiouáéíóú": return stem[:-1] + "z" + e
    return stem + e

def verb_forms(v):
    inf = v["es"].split(" ")[0]
    out = {inf}
    refl = inf.endswith("se")
    if refl: inf = inf[:-2]; out.add(inf)
    end, stem = inf[-2:], inf[:-2]
    if end not in END: return out | set(v.get("forms", []))
    vt = v.get("vt")
    for tense, ends in END[end].items():
        for k, e in enumerate(ends):
            s = stem
            if vt in ("e→ie", "o→ue", "u→ue", "e→i") and tense in ("pres", "subj", "imp") and not (tense in ("pres", "subj") and k in (3, 4)) and not (tense == "imp" and k == 2):
                s = stem_change(stem, vt)
            out.add(orth(s, e, end))
    for e in FUT: out.add(inf + e)
    for e in COND: out.add(inf + e)
    out |= set(f.lower() for f in v.get("forms", []))
    return out

def bare(es):
    return re.sub(r"^(el|la|los|las) ", "", es)

def word_forms(w):
    wt, es = w["wt"], w["es"].lower()
    f = set()
    if wt == "V": return verb_forms(w)
    if wt == "N":
        b = bare(es); f.add(b)
        pl = w.get("pl")
        f.add(bare(pl.lower()) if pl else (b + "s" if re.search(r"[aeiouáéó]$", b) else b + "es"))
        if w.get("f"): fb = bare(w["f"].lower()); f |= {fb, fb + "s"}
    elif wt == "Adj":
        b = es; f.add(b)
        if b.endswith("o"): s = b[:-1]; f |= {s + "a", s + "os", s + "as"}
        elif re.search(r"[eí]$", b): f.add(b + "s")
        else: f |= {b + "es"}
        if w.get("f"): fb = w["f"].lower(); f |= {fb, fb + "s"}
        # Akzentverlust im Plural: alemán → alemanes
        f |= {strip_acc(x) for x in list(f) if x.endswith(("es", "as", "a"))} - {strip_acc(b)} if re.search(r"[áéíóú]n$", b) else set()
    else:
        f.add(es)
        if w.get("f"): f.add(w["f"].lower())
    f |= set(x.lower() for x in w.get("forms", []))
    toks = set()
    for x in f: toks |= set(tokens(x))
    return toks

# ---------------- Laden ----------------
def load(path):
    try:
        with open(path, encoding="utf-8") as fh: return json.load(fh)
    except FileNotFoundError: return None
    except json.JSONDecodeError as ex: E(path, f"kein gültiges JSON: {ex}"); return None

clusters = load(os.path.join(ROOT, "clusters.json"))["clusters"]
func = load(os.path.join(ROOT, "func_words.json")) or {}
only = [a for a in sys.argv[1:] if not a.startswith("--")]
strict = "--strict" in sys.argv


CODES = json.load(open(os.path.join(ROOT, "codes.json"), encoding="utf-8"))


def norm_sp(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


PUZ_LEN = {"A1": (3, 6), "A2": (4, 8), "B1": (6, 10), "B2": (8, 14), "C1": (10, 18)}
CLIT = ["me", "te", "se", "lo", "la", "le", "nos", "os", "los", "las", "les"]
def clitic_ok(t):
    """Imperativ/Infinitiv/Gerundium mit angehängten Pronomen (llámame, dámelo, verlo) gilt als bekannt, wenn der Stamm bekannt ist."""
    for _ in range(2):
        for c in sorted(CLIT, key=len, reverse=True):
            if t.endswith(c) and len(t) > len(c) + 2:
                b = t[:-len(c)]
                if b in known or strip_acc(b) in known_na: return True
                t = b; break
        else: return False
    return False

known = set()            # bekannte Wortformen bis einschließlich aktuellem Cluster
known_na = set()
seen_ids, seen_es = {}, {}
form_owner = {}          # Wortform -> ids (für Wiederholungszählung)
multi = {}               # mehrteilige Einträge -> Phrasen
summary = []

for ci, c in enumerate(clusters):
    cid, lvl = c["id"], c["level"]
    for L in LEVELS[:LEVELS.index(lvl) + 1]:
        known |= set(x.lower() for x in func.get(L, []))
    folder = os.path.join(ROOT, cid)
    words = load(os.path.join(folder, "words.json"))
    texts = load(os.path.join(folder, "texts.json"))
    if words is None and texts is None:
        summary.append(f"{cid:8} – noch leer")
        continue
    check = not only or cid in only
    words = words or []
    scen_ok = {s["n"] for s in c["scenarios"]}
    new_forms = {}
    for w in words:
        where = f"{cid}/{w.get('id', '?')}"
        for k in ("id", "es", "de", "wt", "lvl", "cl", "scen", "kind", "ex"):
            if k not in w and check: E(where, f"Feld '{k}' fehlt")
        if "id" not in w: continue
        if w["id"] in seen_ids and check: E(where, f"id doppelt (schon in {seen_ids[w['id']]})")
        seen_ids[w["id"]] = cid
        key = (w.get("es", "").lower(), w.get("wt"))
        if key in seen_es and check: W(where, f"'{w['es']}' gibt es schon als {seen_es[key]}")
        seen_es[key] = w["id"]
        if not check: pass
        else:
            if w.get("wt") not in WT: E(where, f"unbekannte Wortart '{w.get('wt')}'")
            if w.get("kind") not in KIND: E(where, f"kind muss core oder topic sein")
            if w.get("lvl") != lvl: E(where, f"Stufe {w.get('lvl')} passt nicht zum Cluster ({lvl})")
            if w.get("cl") != cid: E(where, f"cl '{w.get('cl')}' passt nicht zum Ordner")
            bad = set(w.get("scen", [])) - scen_ok
            if bad: E(where, f"Szenario {sorted(bad)} gehört nicht zu diesem Cluster")
            if not isinstance(w.get("de"), list) or not w.get("de"): E(where, "de muss eine nicht-leere Liste sein")
            ex = w.get("ex")
            if not (isinstance(ex, list) and len(ex) == 2 and all(isinstance(x, str) and x for x in ex)): E(where, "ex muss [Spanisch, Deutsch] sein")
            if w.get("wt") == "N":
                g = w.get("g")
                if g not in ("m", "f"): E(where, "Nomen braucht g = m oder f")
                art = w["es"].split(" ")[0].lower()
                b = strip_acc(bare(w["es"].lower()).split(" ")[0])
                if art in ("el", "la") and not w["es"][0].isupper():
                    if art == "la" and g == "m": E(where, "Artikel la, aber g = m")
                    if art == "el" and g == "f" and b not in {strip_acc(x) for x in EL_FEM}: E(where, "Artikel el, aber g = f (nur bei betontem a erlaubt, z. B. el agua)")
                elif not w["es"][0].isupper() and art not in ("el", "la") and not w.get("noart"):
                    W(where, "Nomen ohne Artikel – Nomen immer mit Artikel lernen")
            if re.search(r"(cion|sion)$", w.get("es", "")): E(where, "Akzent fehlt: -ción / -sión")
            if w.get("wt") == "V" and w.get("vt") == "irr" and not w.get("forms"): E(where, "unregelmäßiges Verb braucht forms (mindestens Präsens)")
            if ex and isinstance(ex, list) and ex:
                own = word_forms(w)
                if not (own & set(tokens(ex[0]))) and w.get("wt") != "Chunk":
                    W(where, f"Beispielsatz enthält das Wort nicht erkennbar: „{ex[0]}“")
        fs = word_forms(w)
        new_forms[w["id"]] = fs
        phr = [x.lower() for x in [bare(w["es"]), w.get("f", ""), w.get("pl", "")] if x and " " in bare(x)]
        if phr: multi[w["id"]] = [" ".join(tokens(bare(x))) for x in phr]
        else:
            for f_ in fs: form_owner.setdefault(f_, set()).add(w["id"])
    for fs in new_forms.values(): known |= fs
    known_na |= {strip_acc(x) for x in known}
    fa = load(os.path.join(folder, "forms_add.json")) or {}   # zusätzliche Formen bekannter Verben (id -> Liste)
    for _id, lst in fa.items():
        for x in lst: known |= set(tokens(x))
    known_na |= {strip_acc(x) for x in known}
    # Beispielsätze: unbekannte Wörter (Namen aus texts.json ausgenommen)
    names = {n.lower() for n in (texts or {}).get("names", [])}
    if check:
        for w in words:
            ex = w.get("ex")
            if isinstance(ex, list) and ex:
                unk = [t for t in tokens(ex[0]) if t not in known and t not in names and not clitic_ok(t)]
                if unk: W(f"{cid}/{w['id']}", f"Beispielsatz nutzt unbekannte Wörter: {', '.join(sorted(set(unk)))}")
    # Texte
    use = Counter()
    if texts:
        for t in texts.get("texts", []):
            where = f"{cid}/{t.get('id', '?')}"
            kind = t.get("kind")
            if t.get("scen") not in scen_ok and check: E(where, "Szenario gehört nicht zu diesem Cluster")
            if kind not in COVER and check: E(where, f"kind '{kind}' unbekannt (read, listen, role, parrot)")
            parts = []
            if "es" in t: parts.append(t["es"])
            parts += [q.get("q", "") for q in t.get("questions", [])] + [o for q in t.get("questions", []) for o in q.get("o", [])]
            for ln in t.get("lines", []):
                parts.append(ln.get("es") or ln.get("model", ""))
                if check and not ln.get("you") and kind != "parrot" and "who" not in ln: E(where, "Zeile ohne Sprecher (who)")
                if check and ln.get("you"):
                    for a in ln.get("accept", []):
                        try:
                            if not re.search(a, strip_acc(ln.get("model", "").lower())) and not re.search(a, ln.get("model", "").lower()):
                                E(where, f"Musterlösung „{ln.get('model')}“ passt nicht zu accept '{a}'")
                        except re.error as ex: E(where, f"accept '{a}' ist kein gültiger regulärer Ausdruck: {ex}")
            if check and kind in ("listen", "role"):
                for who in {ln.get("who") for ln in t.get("lines", []) if ln.get("who")}:
                    if who not in t.get("voices", {}): E(where, f"Sprecher '{who}' hat keine Stimme in voices")
            gloss = set()
            for gk in t.get("gloss", {}): gloss |= set(tokens(gk))
            toks = [x for p in parts for x in tokens(p)]
            content = [x for x in toks if x not in names]
            unk = [x for x in content if x not in known and x not in gloss and not clitic_ok(x)]
            for x in content:
                for o in form_owner.get(x, ()): use[o] += 1
            joined = " " + " ".join(toks) + " "
            for i_, phs in multi.items():
                if any(f" {ph} " in joined for ph in phs): use[i_] += 1
            if check and content:
                cov = 1 - len(unk) / len(content)
                if cov < COVER.get(kind, 0.95):
                    E(where, f"nur {cov:.0%} bekannte Wörter (Ziel {COVER.get(kind, .95):.0%}); unbekannt: {', '.join(sorted(set(unk)))}")
                elif unk:
                    W(where, f"unbekannt (nicht im Glossar): {', '.join(sorted(set(unk)))}")
                if kind == "read":
                    lo, hi = READ_LEN[lvl]
                    n_ = len(tokens(t.get("es", "")))
                    if not lo <= n_ <= hi: W(where, f"{n_} Wörter, Planwert {lo}–{hi}")
                for q in t.get("questions", []):
                    if not (0 <= q.get("a", -1) < len(q.get("o", []))): E(where, f"Frage „{q.get('q')}“: Lösung a zeigt auf keine Option")
                if kind in ("read", "listen") and len(t.get("questions", [])) < 2: W(where, "weniger als 2 Verständnisfragen")
    # Satzpuzzles: alle Wörter und Fallen bekannt, Fallen nicht im Satz, Länge passend
    pz = load(os.path.join(folder, "puzzles.json"))
    if pz:
        lo, hi = PUZ_LEN[lvl]
        for p_ in pz.get("items", []):
            where = f"{cid}/{p_.get('id', '?')}"
            tk = tokens(p_.get("es", ""))
            if check:
                unk = [x for x in tk if x not in known and x not in names and not clitic_ok(x)]
                if unk: E(where, f"Satzpuzzle mit unbekannten Wörtern: {', '.join(sorted(set(unk)))}")
                if p_.get("scen") not in scen_ok: E(where, f"Szenario {p_.get('scen')} gehört nicht zu diesem Cluster")
                if not lo <= len(tk) <= hi: W(where, f"{len(tk)} Wörter, Satzpuzzle {lvl} braucht {lo}–{hi}")
                for tr in p_.get("traps", []):
                    if tr.lower() in tk: E(where, f"Falle „{tr}“ steht im Satz")
                    elif tr.lower() not in known: W(where, f"Falle „{tr}“ ist unbekannt")
            for x in tk:
                for o in form_owner.get(x, ()): use[o] += 1
    # Szenarien: nur bekannte Wörter, gültige Codes, Musterantwort passt auf die Erkennungsmuster
    scs = load(os.path.join(folder, "scenarios.json"))
    if scs:
        have = set()
        for sc in scs.get("scenarios", []):
            have.add(sc.get("n"))
            for u in sc.get("units", []):
                where = f"{cid}/S{sc.get('n')}/{u.get('kind')}{'-test' if u.get('test') else ''}"
                spanish = []
                for it in u.get("choice", []):
                    spanish += [it["s"]] + it["o"]
                    if len(set(it["o"])) != len(it["o"]): E(where, f"doppelte Option: {it['s']}")
                    if not 0 <= it.get("a", -1) < len(it["o"]): E(where, f"Lösung zeigt auf keine Option: {it['s']}")
                    if it.get("code") not in CODES: E(where, f"unbekannter Code {it.get('code')}")
                for it in u.get("type", []):
                    spanish += [it["s"]] + it["a"]
                    if it.get("code") not in CODES: E(where, f"unbekannter Code {it.get('code')}")
                for it in u.get("order", []):
                    spanish.append(it.get("es") or " ".join(it["w"]))
                    if it.get("code") not in CODES: E(where, f"unbekannter Code {it.get('code')}")
                for st in u.get("steps", []):
                    if "es" in st: spanish.append(st["es"])
                    if st.get("you") == "choice":
                        oks = [o for o in st["o"] if o.get("ok")]
                        if len(oks) != 1: E(where, f"„{st['q']}“: genau eine richtige Option nötig")
                        for o in st["o"]:
                            if not st.get("o_de"): spanish.append(o["t"])
                            if not o.get("ok") and o.get("code") not in CODES: E(where, f"unbekannter Code {o.get('code')}")
                    if st.get("you") == "type":
                        spanish.append(st["model"])
                        nm = norm_sp(st["model"])
                        for rx in st.get("acc", []):
                            try:
                                if not re.search(rx, nm): E(where, f"Muster /{rx}/ passt nicht auf die Musterantwort „{st['model']}“")
                            except re.error as ex: E(where, f"Muster /{rx}/ ungültig: {ex}")
                        if not st.get("acc"): E(where, f"„{st['q']}“: keine Erkennungsmuster (acc)")
                        alts = [x for r in st.get("acc", []) for x in re.sub(r"^\(\?<!\\w\)\(\?:|\)\(\?!\\w\)$", "", r).split("|")]
                        if len(st.get("acc", [])) == 1 and alts and max(len(x) for x in alts) <= 3 and len(nm.split()) > 3:
                            W(where, f"„{st['q']}“: nur ein kurzes Erkennungsmuster für eine längere Antwort")
                    if u.get("test") and st.get("you") == "choice": W(where, "Generalprobe sollte nur freie Antworten haben")
                if check:
                    unk = set()
                    for t in spanish:
                        t = re.sub(r"\([^)]*\)", " ", t).replace("___", " ")
                        unk |= {x for x in tokens(t) if x not in known and x not in names and not clitic_ok(x)}
                    if unk: E(where, f"unbekannte Wörter: {', '.join(sorted(unk))}")
                for t in spanish:
                    for x in tokens(t):
                        for o in form_owner.get(x, ()): use[o] += 1
        if check and scen_ok - have: W(cid, f"Szenarien ohne Ausarbeitung: {sorted(scen_ok - have)}")
    if check:
        unused = [w["id"] for w in words if use[w["id"]] == 0]
        if unused: W(cid, f"{len(unused)} Wörter kommen in keinem Text vor (müssen dann in Aufgaben auftauchen): {', '.join(unused[:25])}{' …' if len(unused) > 25 else ''}")
        target = c.get("newWords", 0)
        if target and not 0.8 * target <= len(words) <= 1.2 * target:
            W(cid, f"{len(words)} neue Wörter, Planwert {target} (±20 %)")
        kinds = Counter(w.get("kind") for w in words)
        nt = len(texts.get("texts", [])) if texts else 0
        cov_s = {t.get("scen") for t in (texts or {}).get("texts", [])}
        miss = sorted(scen_ok - cov_s)
        if miss: W(cid, f"Szenarien ohne Texte: {miss}")
        summary.append(f"{cid:8} {len(words):4} Wörter (core {kinds['core']}, topic {kinds['topic']}) · {nt} Texte")

print("\n".join(summary))
print()
for m in err: print(m)
for m in warn: print(m)
print(f"\n{len(err)} Fehler, {len(warn)} Warnungen")
sys.exit(1 if err or (strict and warn) else 0)
