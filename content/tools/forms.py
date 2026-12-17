"""Wortformen erzeugen (Konjugation, Plural, Femininum). Gemeinsam genutzt von
check_content.py (bekannte Wörter) und build_forms.py (Suche nach Formen in der App)."""

import re
import unicodedata


def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)


def tokens(s):
    return [t.lower() for t in TOKEN.findall(s)]


# ---------------- Formen erzeugen ----------------
END = {
    "ar": {
        "pres": ["o", "as", "a", "amos", "áis", "an"],
        "indef": ["é", "aste", "ó", "amos", "asteis", "aron"],
        "imperf": ["aba", "abas", "aba", "ábamos", "abais", "aban"],
        "subj": ["e", "es", "e", "emos", "éis", "en"],
        "subjimp": ["ara", "aras", "ara", "áramos", "arais", "aran"],
        "imp": ["a", "e", "ad", "en"],
        "part": ["ado", "ando"],
    },
    "er": {
        "pres": ["o", "es", "e", "emos", "éis", "en"],
        "indef": ["í", "iste", "ió", "imos", "isteis", "ieron"],
        "imperf": ["ía", "ías", "ía", "íamos", "íais", "ían"],
        "subj": ["a", "as", "a", "amos", "áis", "an"],
        "subjimp": ["iera", "ieras", "iera", "iéramos", "ierais", "ieran"],
        "imp": ["e", "a", "ed", "an"],
        "part": ["ido", "iendo"],
    },
    "ir": {
        "pres": ["o", "es", "e", "imos", "ís", "en"],
        "indef": ["í", "iste", "ió", "imos", "isteis", "ieron"],
        "imperf": ["ía", "ías", "ía", "íamos", "íais", "ían"],
        "subj": ["a", "as", "a", "amos", "áis", "an"],
        "subjimp": ["iera", "ieras", "iera", "iéramos", "ierais", "ieran"],
        "imp": ["e", "a", "id", "an"],
        "part": ["ido", "iendo"],
    },
}
FUT = ["é", "ás", "á", "emos", "éis", "án"]
COND = ["ía", "ías", "ía", "íamos", "íais", "ían"]


def stem_change(stem, vt):
    m = {"e→ie": ("e", "ie"), "o→ue": ("o", "ue"), "e→i": ("e", "i"), "u→ue": ("u", "ue")}.get(vt)
    if not m:
        return stem
    i = stem.rfind(m[0])
    return stem if i < 0 else stem[:i] + m[1] + stem[i + 1 :]


def orth(stem, e, end):
    """Rechtschreibwechsel vor Endungen mit e/é (-ar) bzw. o/a (-er/-ir)."""
    if end == "ar" and e[:1] in ("e", "é"):
        if stem.endswith("g"):
            return stem + "u" + e
        if stem.endswith("c"):
            return stem[:-1] + "qu" + e
        if stem.endswith("z"):
            return stem[:-1] + "c" + e
        if stem.endswith("gu"):
            return stem[:-1] + "ü" + e
    if end in ("er", "ir") and e[:1] in ("o", "a", "á"):
        if stem.endswith("g") and not stem.endswith("gu"):
            return stem[:-1] + "j" + e
        if stem.endswith("gu"):
            return stem[:-1] + e
        if stem.endswith("c") and len(stem) > 1 and stem[-2] not in "aeiouáéíóú":
            return stem[:-1] + "z" + e
    return stem + e


def verb_forms(v):
    inf = v["es"].split(" ")[0]
    out = {inf}
    refl = inf.endswith("se")
    if refl:
        inf = inf[:-2]
        out.add(inf)
    end, stem = inf[-2:], inf[:-2]
    if end not in END:
        return out | set(v.get("forms", []))
    vt = v.get("vt")
    for tense, ends in END[end].items():
        for k, e in enumerate(ends):
            s = stem
            if (
                vt in ("e→ie", "o→ue", "u→ue", "e→i")
                and tense in ("pres", "subj", "imp")
                and not (tense in ("pres", "subj") and k in (3, 4))
                and not (tense == "imp" and k == 2)
            ):
                s = stem_change(stem, vt)
            out.add(orth(s, e, end))
    for e in FUT:
        out.add(inf + e)
    for e in COND:
        out.add(inf + e)
    out |= set(f.lower() for f in v.get("forms", []))
    return out


def bare(es):
    return re.sub(r"^(el|la|los|las) ", "", es)


def word_forms(w):
    wt, es = w["wt"], w["es"].lower()
    f = set()
    if wt == "V":
        return verb_forms(w)
    if wt == "N":
        b = bare(es)
        f.add(b)
        pl = w.get("pl")
        f.add(bare(pl.lower()) if pl else (b + "s" if re.search(r"[aeiouáéó]$", b) else b + "es"))
        if w.get("f"):
            fb = bare(w["f"].lower())
            f |= {fb, fb + "s"}
    elif wt == "Adj":
        b = es
        f.add(b)
        if b.endswith("o"):
            s = b[:-1]
            f |= {s + "a", s + "os", s + "as"}
        elif re.search(r"[eí]$", b):
            f.add(b + "s")
        else:
            f |= {b + "es"}
        if w.get("f"):
            fb = w["f"].lower()
            f |= {fb, fb + "s"}
        # Akzentverlust im Plural: alemán → alemanes
        f |= (
            {strip_acc(x) for x in list(f) if x.endswith(("es", "as", "a"))} - {strip_acc(b)}
            if re.search(r"[áéíóú]n$", b)
            else set()
        )
    else:
        f.add(es)
        if w.get("f"):
            f.add(w["f"].lower())
    f |= set(x.lower() for x in w.get("forms", []))
    toks = set()
    for x in f:
        toks |= set(tokens(x))
    return toks
