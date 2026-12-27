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
from collections import Counter
from fileio import read_json  # tools/ liegt beim Aufruf im Suchpfad

ROOT = os.environ.get("CONTENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = ["A1", "A2", "B1", "B2", "C1"]
WT = {"N", "V", "Adj", "Adv", "Chunk", "Num", "FW", "Konj", "Präp", "Pron", "Interj"}
KIND = {"core", "topic"}
# Wörter, die weiblich sind, aber el im Singular nehmen (betontes a/ha am Anfang)
EL_FEM = {
    "agua",
    "hambre",
    "aula",
    "águila",
    "alma",
    "arma",
    "área",
    "hacha",
    "hada",
    "ala",
    "ancla",
    "arte",
    "acta",
    "asma",
    "ama",
    "ansia",
    "asta",
    "aguila",
    "hampa",
}
# Männliche Nomen auf -a, die keine der Endungen in EL_A haben
EL_MASC_A = {
    "ampa",
    "iva",
    "mediodía",
    "colega",
    "giga",
    "guía",
    "mapa",
    "pediatra",
    "pesticida",
    "quechua",
    "tequila",
    "tranvía",
    "yoga",
    "día",
}
EL_A = re.compile(r"(ma|ista|asta|eta|euta|crata|pata)$")
LA_S = re.compile(r"(is|us|tos|betes)$")  # la crisis, la tos, la diabetes: Einzahl


def article_problem(es):
    """Artikel und Endung passen nicht zusammen („el bandeja“, „la derechos de autor“)."""
    m = re.match(r"(el|la) (\w+)", es.lower())
    if not m:
        return None
    art, noun = m.groups()
    if art == "el" and noun not in EL_FEM | EL_MASC_A:
        if re.search(r"(ción|sión|dad|tad|tud)$", noun) or (noun.endswith("a") and not EL_A.search(noun)):
            return "Endung spricht für la"
    if art == "la" and re.search(r"[aeo]s$", noun) and not LA_S.search(noun):
        return "Mehrzahl braucht los oder las"
    return None


# Planwerte für Lesetexte (Wörter) je Stufe
READ_LEN = {"A1": (25, 90), "A2": (60, 160), "B1": (120, 260), "B2": (200, 420), "C1": (350, 750)}
COVER = {"read": 0.95, "listen": 0.95, "role": 0.98, "parrot": 1.0}  # Anteil bekannter Wörter (ohne Glossar)
TENSE_LEVEL = {
    "pres": "A1",
    "part": "A1",
    "indef": "A2",
    "imperf": "A2",
    "imp": "A2",
    "fut": "B1",
    "cond": "B1",
    "subj": "B1",
    "subjimp": "B2",
}

err, warn = [], []


def E(where, msg):
    err.append(f"FEHLER  {where}: {msg}")


def W(where, msg):
    warn.append(f"Warnung {where}: {msg}")


def no_brackets(where, answers):
    """Was in Klammern steht, tippt niemand mit ein."""
    for a in answers:
        if "(" in a:
            E(where, f"Klammerzusatz in der Lösung: {a}")


from forms import bare, strip_acc, tokens, word_forms  # tools/ liegt beim Aufruf im Suchpfad


# ---------------- Laden ----------------
def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as ex:
        E(path, f"kein gültiges JSON: {ex}")
        return None


clusters = load(os.path.join(ROOT, "clusters.json"))["clusters"]
func = load(os.path.join(ROOT, "func_words.json")) or {}
only = [a for a in sys.argv[1:] if not a.startswith("--")]
strict = "--strict" in sys.argv


CODES = read_json(os.path.join(ROOT, "codes.json"))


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
                b = t[: -len(c)]
                if b in known or strip_acc(b) in known_na:
                    return True
                t = b
                break
        else:
            return False
    return False


known = set()  # bekannte Wortformen bis einschließlich aktuellem Cluster
known_na = set()
seen_ids, seen_es = {}, {}
form_owner = {}  # Wortform -> ids (für Wiederholungszählung)
multi = {}  # mehrteilige Einträge -> Phrasen
summary = []


lesson_ids = set()
check_ids = set()  # Nachprüfungen: keine eigenen Einstufungsfragen
# alle Wörter aller Cluster: Lektionen dürfen Wörter späterer Cluster einführen (über "words")
all_ids = {w["id"]: w for c_ in clusters for w in (load(os.path.join(ROOT, c_["id"], "words.json")) or [])}


def check_lesson(L, where, n_blocks):
    """Prüft eine Lektion (oder Nachprüfung) und gibt alle spanischen Texte zurück."""
    sp = []

    def code(c):
        if c not in CODES:
            E(where, f"unbekannter Code {c}")

    def opt(it, a="a", o="o"):
        if not 0 <= it.get(a, -1) < len(it.get(o, [])):
            E(where, f"Lösung zeigt auf keine Option: {it.get('s') or it.get('q')}")

    for line in L.get("parrot", []):  # Nachsprechen: "Spanisch | Deutsch"
        parts = [x.strip() for x in line.split("|")]
        if len(parts) != 2 or not all(parts):
            E(where, f"Nachsprechen braucht „Spanisch | Deutsch“: {line}")
        else:
            sp.append(parts[0])
    if "block" in L and not 0 <= L["block"] < n_blocks:
        E(where, f"Block {L['block']} gibt es in diesem Cluster nicht")
    for wid in L.get("words", []):
        if wid not in all_ids:
            E(where, f"unbekannte Wort-ID {wid}")
    for it in L.get("choice", []) + L.get("mixed", []):
        code(it.get("code"))
        opt(it)
        if it.get("r"):
            opt(it, "ra", "r")
        # nur der Satz mit der richtigen Option zählt: falsche Optionen sind oft absichtlich falsche Formen
        if 0 <= it.get("a", -1) < len(it.get("o", [])) and not it.get("de"):
            sp.append(it["s"].replace("___", it["o"][it["a"]]))
    for it in L.get("type", []):
        code(it.get("code"))
        n_gap = it["s"].count("___")
        if n_gap > 1 and any(len(a.split()) != n_gap for a in it["a"]):
            E(where, f"{n_gap} Lücken, aber die Antwort hat eine andere Wortzahl: {it['s']}")
        no_brackets(where, it["a"])
        sp.append(it["s"].replace("___", it["a"][0]))
        sp += it["a"]
    for it in L.get("order", []):
        code(it.get("code"))
        sp.append(" ".join(it["w"]))
    for it in L.get("srs", []):
        code(it.get("code"))
        sp += [v[1] for v in it.get("vars", [])]
        if not any(a.startswith("-") for a in it.get("a", [])):  # gefragt ist eine Endung („-amos“), kein Wort
            no_brackets(where, it.get("a", []))
            sp += it.get("a", [])
    n = L.get("notice")
    if n:
        sp.append(n["text"])
        opt(n["q"])
        # die App teilt den Text an Leerzeichen und vergleicht kleingeschrieben ohne Satzzeichen
        in_text = {re.sub(r"[¿?¡!.,—;:]", "", w.lower()) for w in n["text"].split(" ")}
        for t in n.get("targets", []):
            if t != t.lower() or " " in t or t not in in_text:
                E(where, f"Beobachten-Ziel „{t}“ lässt sich nicht antippen (ein Wort, klein, wie im Text)")
    r = L.get("read")
    if r:
        sp += (
            [r["text"]]
            + [q["q"] for q in r["q"]]
            + [q["o"][q["a"]] for q in r["q"] if 0 <= q.get("a", -1) < len(q["o"])]
        )
        for q in r["q"]:
            opt(q)
    w = L.get("write")
    if w:
        sp.append(w["model"])
        for c in w.get("codes", []):
            code(c)
        for q in w.get("req", []):
            try:
                hits = len(re.findall(q["re"], w["model"], re.I))
            except re.error as ex:
                E(where, f"Pflichtmuster /{q['re']}/ ungültig: {ex}")
                continue
            if hits > 0 if q.get("neg") else hits < q.get("min", 1):
                E(where, f"Pflichtmuster „{q['label']}“ /{q['re']}/ passt nicht auf die Musterlösung")
    return sp


for c in clusters:
    cid, lvl = c["id"], c["level"]
    for L in LEVELS[: LEVELS.index(lvl) + 1]:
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
            if k not in w and check:
                E(where, f"Feld '{k}' fehlt")
        if "id" not in w:
            continue
        if w["id"] in seen_ids and check:
            E(where, f"id doppelt (schon in {seen_ids[w['id']]})")
        seen_ids[w["id"]] = cid
        key = (w.get("es", "").lower(), w.get("wt"))
        if key in seen_es and check:
            W(where, f"'{w['es']}' gibt es schon als {seen_es[key]}")
        seen_es[key] = w["id"]
        if not check:
            pass
        else:
            if w.get("wt") not in WT:
                E(where, f"unbekannte Wortart '{w.get('wt')}'")
            if w.get("kind") not in KIND:
                E(where, "kind muss core oder topic sein")
            if w.get("lvl") != lvl:
                E(where, f"Stufe {w.get('lvl')} passt nicht zum Cluster ({lvl})")
            if w.get("cl") != cid:
                E(where, f"cl '{w.get('cl')}' passt nicht zum Ordner")
            bad = set(w.get("scen", [])) - scen_ok
            if bad:
                E(where, f"Szenario {sorted(bad)} gehört nicht zu diesem Cluster")
            if not isinstance(w.get("de"), list) or not w.get("de"):
                E(where, "de muss eine nicht-leere Liste sein")
            if problem := article_problem(w.get("es", "")):
                E(where, f"„{w['es']}“: {problem}")
            ex = w.get("ex")
            if not (isinstance(ex, list) and len(ex) == 2 and all(isinstance(x, str) and x for x in ex)):
                E(where, "ex muss [Spanisch, Deutsch] sein")
            if w.get("wt") == "N":
                g = w.get("g")
                if g not in ("m", "f"):
                    E(where, "Nomen braucht g = m oder f")
                art = w["es"].split(" ")[0].lower()
                b = strip_acc(bare(w["es"].lower()).split(" ")[0])
                if art in ("el", "la") and not w["es"][0].isupper():
                    if art == "la" and g == "m":
                        E(where, "Artikel la, aber g = m")
                    if art == "el" and g == "f" and b not in {strip_acc(x) for x in EL_FEM}:
                        E(where, "Artikel el, aber g = f (nur bei betontem a erlaubt, z. B. el agua)")
                elif not w["es"][0].isupper() and art not in ("el", "la") and not w.get("noart"):
                    W(where, "Nomen ohne Artikel – Nomen immer mit Artikel lernen")
            if re.search(r"(cion|sion)$", w.get("es", "")):
                E(where, "Akzent fehlt: -ción / -sión")
            if w.get("wt") == "V" and w.get("vt") == "irr" and not w.get("forms"):
                E(where, "unregelmäßiges Verb braucht forms (mindestens Präsens)")
            if ex and isinstance(ex, list) and ex:
                own = word_forms(w)
                if not (own & set(tokens(ex[0]))) and w.get("wt") != "Chunk":
                    W(where, f"Beispielsatz enthält das Wort nicht erkennbar: „{ex[0]}“")
        fs = word_forms(w)
        new_forms[w["id"]] = fs
        phr = [x.lower() for x in [bare(w["es"]), w.get("f", ""), w.get("pl", "")] if x and " " in bare(x)]
        if phr:
            multi[w["id"]] = [" ".join(tokens(bare(x))) for x in phr]
        else:
            for f_ in fs:
                form_owner.setdefault(f_, set()).add(w["id"])
    for fs in new_forms.values():
        known |= fs
    known_na |= {strip_acc(x) for x in known}
    fa = load(os.path.join(folder, "forms_add.json")) or {}  # zusätzliche Formen bekannter Verben (id -> Liste)
    for _id, lst in fa.items():
        for x in lst:
            known |= set(tokens(x))
    known_na |= {strip_acc(x) for x in known}
    # Beispielsätze: unbekannte Wörter (Namen aus texts.json ausgenommen)
    names = {n.lower() for n in (texts or {}).get("names", [])}
    if check:
        for w in words:
            ex = w.get("ex")
            if isinstance(ex, list) and ex:
                unk = [t for t in tokens(ex[0]) if t not in known and t not in names and not clitic_ok(t)]
                if unk:
                    W(f"{cid}/{w['id']}", f"Beispielsatz nutzt unbekannte Wörter: {', '.join(sorted(set(unk)))}")
    # Texte
    use = Counter()
    if texts:
        for t in texts.get("texts", []):
            where = f"{cid}/{t.get('id', '?')}"
            kind = t.get("kind")
            if t.get("scen") not in scen_ok and check:
                E(where, "Szenario gehört nicht zu diesem Cluster")
            if kind not in COVER and check:
                E(where, f"kind '{kind}' unbekannt (read, listen, role, parrot)")
            parts = []
            if "es" in t:
                parts.append(t["es"])
            parts += [q.get("q", "") for q in t.get("questions", [])] + [
                o for q in t.get("questions", []) for o in q.get("o", [])
            ]
            for ln in t.get("lines", []):
                parts.append(ln.get("es") or ln.get("model", ""))
                if check and not ln.get("you") and kind != "parrot" and "who" not in ln:
                    E(where, "Zeile ohne Sprecher (who)")
                if check and ln.get("you"):
                    for a in ln.get("accept", []):
                        try:
                            if not re.search(a, strip_acc(ln.get("model", "").lower())) and not re.search(
                                a, ln.get("model", "").lower()
                            ):
                                E(where, f"Musterlösung „{ln.get('model')}“ passt nicht zu accept '{a}'")
                        except re.error as ex:
                            E(where, f"accept '{a}' ist kein gültiger regulärer Ausdruck: {ex}")
            if check and kind == "read":  # wird als Einheit „Lesen“ im Szenario gezeigt
                if not t.get("questions"):
                    E(where, "Lesetext ohne Fragen")
                for q in t.get("questions", []):
                    if len(set(q.get("o", []))) != len(q.get("o", [])):
                        E(where, f"doppelte Option: {q.get('q')}")
                    if not 0 <= q.get("a", -1) < len(q.get("o", [])):
                        E(where, f"Lösung zeigt auf keine Option: {q.get('q')}")
            if check and kind in ("listen", "role"):
                for who in {ln.get("who") for ln in t.get("lines", []) if ln.get("who")}:
                    if who not in t.get("voices", {}):
                        E(where, f"Sprecher '{who}' hat keine Stimme in voices")
            gloss = set()
            for gk in t.get("gloss", {}):
                gloss |= set(tokens(gk))
            toks = [x for p in parts for x in tokens(p)]
            content = [x for x in toks if x not in names]
            unk = [x for x in content if x not in known and x not in gloss and not clitic_ok(x)]
            for x in content:
                for o in form_owner.get(x, ()):
                    use[o] += 1
            joined = " " + " ".join(toks) + " "
            for i_, phs in multi.items():
                if any(f" {ph} " in joined for ph in phs):
                    use[i_] += 1
            if check and content:
                cov = 1 - len(unk) / len(content)
                if cov < COVER.get(kind, 0.95):
                    E(
                        where,
                        f"nur {cov:.0%} bekannte Wörter (Ziel {COVER.get(kind, 0.95):.0%}); unbekannt: {', '.join(sorted(set(unk)))}",
                    )
                elif unk:
                    W(where, f"unbekannt (nicht im Glossar): {', '.join(sorted(set(unk)))}")
                if kind == "read":
                    lo, hi = READ_LEN[lvl]
                    n_ = len(tokens(t.get("es", "")))
                    if not lo <= n_ <= hi:
                        W(where, f"{n_} Wörter, Planwert {lo}–{hi}")
                for q in t.get("questions", []):
                    if not (0 <= q.get("a", -1) < len(q.get("o", []))):
                        E(where, f"Frage „{q.get('q')}“: Lösung a zeigt auf keine Option")
                if kind in ("read", "listen") and len(t.get("questions", [])) < 2:
                    W(where, "weniger als 2 Verständnisfragen")
    # Satzpuzzles: alle Wörter und Fallen bekannt, Fallen nicht im Satz, Länge passend
    pz = load(os.path.join(folder, "puzzles.json"))
    if pz:
        lo, hi = PUZ_LEN[lvl]
        for p_ in pz.get("items", []):
            where = f"{cid}/{p_.get('id', '?')}"
            tk = tokens(p_.get("es", ""))
            if check:
                unk = [x for x in tk if x not in known and x not in names and not clitic_ok(x)]
                if unk:
                    E(where, f"Satzpuzzle mit unbekannten Wörtern: {', '.join(sorted(set(unk)))}")
                if p_.get("scen") not in scen_ok:
                    E(where, f"Szenario {p_.get('scen')} gehört nicht zu diesem Cluster")
                if not lo <= len(tk) <= hi:
                    W(where, f"{len(tk)} Wörter, Satzpuzzle {lvl} braucht {lo}–{hi}")
                for tr in p_.get("traps", []):
                    if tr.lower() in tk:
                        E(where, f"Falle „{tr}“ steht im Satz")
                    elif tr.lower() not in known:
                        W(where, f"Falle „{tr}“ ist unbekannt")
            for x in tk:
                for o in form_owner.get(x, ()):
                    use[o] += 1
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
                    if len(set(it["o"])) != len(it["o"]):
                        E(where, f"doppelte Option: {it['s']}")
                    if not 0 <= it.get("a", -1) < len(it["o"]):
                        E(where, f"Lösung zeigt auf keine Option: {it['s']}")
                    if it.get("code") not in CODES:
                        E(where, f"unbekannter Code {it.get('code')}")
                for it in u.get("type", []):
                    no_brackets(where, it["a"])
                    spanish += [it["s"]] + it["a"]
                    if it.get("code") not in CODES:
                        E(where, f"unbekannter Code {it.get('code')}")
                for it in u.get("order", []):
                    spanish.append(it.get("es") or " ".join(it["w"]))
                    if it.get("code") not in CODES:
                        E(where, f"unbekannter Code {it.get('code')}")
                for st in u.get("steps", []):
                    if "es" in st:
                        spanish.append(st["es"])
                    if st.get("you") == "choice":
                        oks = [o for o in st["o"] if o.get("ok")]
                        if len(oks) != 1:
                            E(where, f"„{st['q']}“: genau eine richtige Option nötig")
                        for o in st["o"]:
                            if not st.get("o_de"):
                                spanish.append(o["t"])
                            if not o.get("ok") and o.get("code") not in CODES:
                                E(where, f"unbekannter Code {o.get('code')}")
                    if st.get("you") == "type":
                        spanish.append(st["model"])
                        nm = norm_sp(st["model"])
                        for rx in st.get("acc", []):
                            try:
                                if not re.search(rx, nm):
                                    E(where, f"Muster /{rx}/ passt nicht auf die Musterantwort „{st['model']}“")
                            except re.error as ex:
                                E(where, f"Muster /{rx}/ ungültig: {ex}")
                        if not st.get("acc"):
                            E(where, f"„{st['q']}“: keine Erkennungsmuster (acc)")
                        alts = [
                            x
                            for r in st.get("acc", [])
                            for x in re.sub(r"^\(\?<!\\w\)\(\?:|\)\(\?!\\w\)$", "", r).split("|")
                        ]
                        if (
                            len(st.get("acc", [])) == 1
                            and alts
                            and max(len(x) for x in alts) <= 3
                            and len(nm.split()) > 3
                        ):
                            W(where, f"„{st['q']}“: nur ein kurzes Erkennungsmuster für eine längere Antwort")
                    if u.get("test") and st.get("you") == "choice":
                        W(where, "Generalprobe sollte nur freie Antworten haben")
                if check:
                    unk = set()
                    for t in spanish:
                        t = re.sub(r"\([^)]*\)", " ", t).replace("___", " ")
                        unk |= {x for x in tokens(t) if x not in known and x not in names and not clitic_ok(x)}
                    if unk:
                        E(where, f"unbekannte Wörter: {', '.join(sorted(unk))}")
                for t in spanish:
                    for x in tokens(t):
                        for o in form_owner.get(x, ()):
                            use[o] += 1
        if check and scen_ok - have:
            W(cid, f"Szenarien ohne Ausarbeitung: {sorted(scen_ok - have)}")
    # Lektionen: bekannte Wörter, gültige Codes und Lösungen, Pflichtmuster passen auf die Musterlösung
    les = load(os.path.join(folder, "lessons.json"))
    for L in (les or {}).get("lessons", []) + ([les["check"]] if les and les.get("check") else []):
        lesson_ids.add(L["id"])
        if L is (les or {}).get("check"):
            check_ids.add(L["id"])
        if not check:
            continue
        where = f"{cid}/{L['id']}"
        spanish = check_lesson(L, where, len(c.get("blocks", [])))
        own = set().union(*[word_forms(all_ids[i]) for i in L.get("words", []) if i in all_ids]) | {
            n.lower() for n in L.get("names", [])
        }
        unk = set()
        for t in spanish:
            t = re.sub(r"\([^)]*\)", " ", t).replace("___", " ")
            unk |= {x for x in tokens(t) if x not in known and x not in names and x not in own and not clitic_ok(x)}
        if unk:
            E(where, f"unbekannte Wörter: {', '.join(sorted(unk))}")
        for t in spanish:
            for x in tokens(t):
                for o in form_owner.get(x, ()):
                    use[o] += 1
    if check:
        unused = [w["id"] for w in words if use[w["id"]] == 0]
        if unused:
            W(
                cid,
                f"{len(unused)} Wörter kommen in keinem Text vor (müssen dann in Aufgaben auftauchen): {', '.join(unused[:25])}{' …' if len(unused) > 25 else ''}",
            )
        target = c.get("newWords", 0)
        if target and not 0.8 * target <= len(words) <= 1.2 * target:
            W(cid, f"{len(words)} neue Wörter, Planwert {target} (±20 %)")
        kinds = Counter(w.get("kind") for w in words)
        nt = len(texts.get("texts", [])) if texts else 0
        cov_s = {t.get("scen") for t in (texts or {}).get("texts", [])}
        miss = sorted(scen_ok - cov_s)
        if miss:
            W(cid, f"Szenarien ohne Texte: {miss}")
        summary.append(f"{cid:8} {len(words):4} Wörter (core {kinds['core']}, topic {kinds['topic']}) · {nt} Texte")

pl = load(os.path.join(ROOT, "placement.json"))
sp_doc = load(os.path.join(ROOT, "speech.json"))
if sp_doc:
    for p_ in sp_doc.get("pairs", []):
        if p_.get("s") not in sp_doc.get("sounds", {}):
            E("speech", f"Minimalpaar {p_.get('id')}: unbekannter Laut {p_.get('s')}")
        if p_["a"]["es"] == p_["b"]["es"]:
            E("speech", f"Minimalpaar {p_.get('id')}: beide Wörter gleich")
pl_ids = [it.get("id") for it in (pl or {}).get("items", [])]
if len(set(pl_ids)) != len(pl_ids) or None in pl_ids:
    E("placement", "Einstufung: IDs fehlen oder doppelt (Builder laufen lassen)")
for lid in sorted(lesson_ids - check_ids - {it.get("lesson") for it in (pl or {}).get("items", [])}):
    E("placement", f"Einstufung: keine Frage für Lektion {lid}")
for lid, n in Counter(it.get("lesson") for it in (pl or {}).get("items", [])).items():
    if n != 3:  # erkannt ab zwei richtigen von drei Antworten
        E("placement", f"Einstufung: Lektion {lid} braucht 3 Fragen, hat {n}")
for it in (pl or {}).get("items", []):
    if it.get("lesson") not in lesson_ids:
        E("placement", f"Einstufung: Lektion {it.get('lesson')} gibt es nicht")
    if it.get("code") not in CODES:
        E("placement", f"unbekannter Code {it.get('code')}")
    if not 0 <= it.get("a", -1) < len(it.get("o", [])):
        E("placement", f"Lösung zeigt auf keine Option: {it.get('s')}")
    if len(set(it.get("o", []))) != 3:  # bei zweien wäre Raten halb richtig
        E("placement", f"Einstufung: {it.get('id')} braucht 3 verschiedene Antworten")

# Wort antippen: jedes Funktionswort braucht eine deutsche Bedeutung (func_words_de.yaml)
gloss = (load(os.path.join(ROOT, "glossary.json")) or {}).get("func", {})
for w in sorted({w for ws in func.values() for w in ws} - set(gloss)):
    E("glossary", f"Funktionswort „{w}“ ohne Übersetzung (func_words_de.yaml)")

print("\n".join(summary))
print()
for m in err:
    print(m)
for m in warn:
    print(m)
print(f"\n{len(err)} Fehler, {len(warn)} Warnungen")
sys.exit(1 if err or (strict and warn) else 0)
