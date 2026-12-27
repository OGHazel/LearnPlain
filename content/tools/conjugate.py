"""Spanische Verben beugen: je Zeit eine Liste mit sechs Personen (yo, tú, él, nosotros, vosotros, ellos).

Aufbau statt Ausnahmelisten: Der Subjuntivo folgt aus der yo-Form, der Subjuntivo imperfecto aus der ellos-Form
des Indefinido. Unregelmäßiges steht einmal beim Grundverb; Ableitungen (mantener, suponer) erben es."""

import re
import unicodedata

PERSONS = ("yo", "tú", "él", "nosotros", "vosotros", "ellos")
TENSES = ("pres", "indef", "imperf", "fut", "cond", "subj", "subjimp")
END = {
    "ar": {
        "pres": ("o", "as", "a", "amos", "áis", "an"),
        "indef": ("é", "aste", "ó", "amos", "asteis", "aron"),
        "imperf": ("aba", "abas", "aba", "ábamos", "abais", "aban"),
        "subj": ("e", "es", "e", "emos", "éis", "en"),
    },
    "er": {
        "pres": ("o", "es", "e", "emos", "éis", "en"),
        "indef": ("í", "iste", "ió", "imos", "isteis", "ieron"),
        "imperf": ("ía", "ías", "ía", "íamos", "íais", "ían"),
        "subj": ("a", "as", "a", "amos", "áis", "an"),
    },
}
END["ir"] = {**END["er"], "pres": ("o", "es", "e", "imos", "ís", "en")}
FUT = ("é", "ás", "á", "emos", "éis", "án")
COND = ("ía", "ías", "ía", "íamos", "íais", "ían")
STRONG = ("e", "iste", "o", "imos", "isteis", "ieron")  # tuve, tuviste … ohne Akzent

STEM = {"e→ie": ("e", "ie"), "o→ue": ("o", "ue"), "u→ue": ("u", "ue"), "e→i": ("e", "i"), "i→ie": ("i", "ie")}
WEAK = {"e→ie": ("e", "i"), "e→i": ("e", "i"), "o→ue": ("o", "u")}  # nur -ir: pidió, durmiendo, sintamos


def _w(s):
    return tuple(s.split())


# Ganz unregelmäßig: diese Zeiten ersetzen die gebildeten. yo = yo-Form im Präsens, past = Stamm des Indefinido,
# fut = Stamm von Futuro/Condicional, tu = Befehlsform
IRR = {
    "ser": {
        "pres": _w("soy eres es somos sois son"),
        "indef": _w("fui fuiste fue fuimos fuisteis fueron"),
        "imperf": _w("era eras era éramos erais eran"),
        "subj": _w("sea seas sea seamos seáis sean"),
        "tu": "sé",
    },
    "ir": {
        "pres": _w("voy vas va vamos vais van"),
        "indef": _w("fui fuiste fue fuimos fuisteis fueron"),
        "imperf": _w("iba ibas iba íbamos ibais iban"),
        "subj": _w("vaya vayas vaya vayamos vayáis vayan"),
        "tu": "ve",
        "ger": "yendo",
    },
    "estar": {
        "pres": _w("estoy estás está estamos estáis están"),
        "past": "estuv",
        "subj": _w("esté estés esté estemos estéis estén"),
    },
    "haber": {
        "pres": _w("he has ha hemos habéis han"),
        "past": "hub",
        "subj": _w("haya hayas haya hayamos hayáis hayan"),
        "fut": "habr",
    },
    "dar": {
        "pres": _w("doy das da damos dais dan"),
        "indef": _w("di diste dio dimos disteis dieron"),
        "subj": _w("dé des dé demos deis den"),
    },
    "ver": {
        "pres": _w("veo ves ve vemos veis ven"),
        "indef": _w("vi viste vio vimos visteis vieron"),
        "imperf": _w("veía veías veía veíamos veíais veían"),
        "part": "visto",
    },
    "prever": {
        "pres": _w("preveo prevés prevé prevemos prevéis prevén"),
        "indef": _w("preví previste previó previmos previsteis previeron"),
        "imperf": _w("preveía preveías preveía preveíamos preveíais preveían"),
        "part": "previsto",
    },
    "oír": {
        "pres": _w("oigo oyes oye oímos oís oyen"),
        "indef": _w("oí oíste oyó oímos oísteis oyeron"),
        "imperf": _w("oía oías oía oíamos oíais oían"),
        "fut": "oir",
        "ger": "oyendo",
        "part": "oído",
    },
    "reír": {
        "pres": _w("río ríes ríe reímos reís ríen"),
        "indef": _w("reí reíste rio reímos reísteis rieron"),
        "imperf": _w("reía reías reía reíamos reíais reían"),
        "subj": _w("ría rías ría riamos riais rían"),
        "fut": "reir",
        "ger": "riendo",
        "part": "reído",
    },
    "freír": {
        "pres": _w("frío fríes fríe freímos freís fríen"),
        "indef": _w("freí freíste frio freímos freísteis frieron"),
        "imperf": _w("freía freías freía freíamos freíais freían"),
        "subj": _w("fría frías fría friamos friais frían"),
        "fut": "freir",
        "ger": "friendo",
        "part": "frito",
    },
    "tener": {"yo": "tengo", "vt": "e→ie", "past": "tuv", "fut": "tendr", "tu": "ten"},
    "venir": {"yo": "vengo", "vt": "e→ie", "past": "vin", "fut": "vendr", "tu": "ven", "ger": "viniendo"},
    "poner": {"yo": "pongo", "past": "pus", "fut": "pondr", "tu": "pon", "part": "puesto"},
    "salir": {"yo": "salgo", "fut": "saldr", "tu": "sal"},
    "valer": {"yo": "valgo", "fut": "valdr"},
    "hacer": {"yo": "hago", "past": "hic", "fut": "har", "tu": "haz", "part": "hecho"},
    "decir": {"yo": "digo", "vt": "e→i", "past": "dij", "fut": "dir", "tu": "di", "ger": "diciendo", "part": "dicho"},
    "predecir": {
        "yo": "predigo",
        "vt": "e→i",
        "past": "predij",
        "tu": "predice",
        "ger": "prediciendo",
        "part": "predicho",
    },
    "satisfacer": {"yo": "satisfago", "past": "satisfic", "fut": "satisfar", "tu": "satisfaz", "part": "satisfecho"},
    "traer": {"yo": "traigo", "past": "traj"},
    "caer": {"yo": "caigo"},
    "saber": {"yo": "sé", "past": "sup", "fut": "sabr", "subj": _w("sepa sepas sepa sepamos sepáis sepan")},
    "caber": {"yo": "quepo", "past": "cup", "fut": "cabr"},
    "poder": {"vt": "o→ue", "past": "pud", "fut": "podr", "ger": "pudiendo"},
    "querer": {"vt": "e→ie", "past": "quis", "fut": "querr"},
    "andar": {"past": "anduv"},
    "abrir": {"part": "abierto"},
    "cubrir": {"part": "cubierto"},
    "escribir": {"part": "escrito"},
    "inscribir": {"part": "inscrito"},
    "suscribir": {"part": "suscrito"},
    "proveer": {"part": "provisto"},
    "imprimir": {"part": "impreso"},
    "morir": {"vt": "o→ue", "part": "muerto"},
    "romper": {"part": "roto"},
    "volver": {"vt": "o→ue", "part": "vuelto"},
    "solver": {"vt": "o→ue", "part": "suelto"},
    "pudrir": {"part": "podrido"},
}
# Grundverben, deren Ableitungen mit Vorsilbe gleich gehen
DERIVE = sorted(
    "tener venir poner salir valer hacer decir traer caer volver solver escribir cubrir abrir reír".split(),
    key=len,
    reverse=True,
)
# Stammwechsel, der im Wörterbuch nicht (oder nur in einer Wendung) steht
VT = {
    **dict.fromkeys("convertir referir arrepentir subarrendar enmendar divertir preferir sentir".split(), "e→ie"),
    **dict.fromkeys("descolgar colgar".split(), "o→ue"),
    "adquirir": "i→ie",
    "discernir": "e→ie",
}
# -iar/-uar mit betontem í/ú: envío, continúo (andere bleiben: cambio, averiguo)
ACCENT_IAR = set(
    "enviar reenviar confiar desconfiar fiar variar ampliar enfriar resfriar guiar criar esquiar espiar desviar vaciar "
    "fotografiar ansiar aliar desafiar contrariar extraviar liar".split()
)
# betonter Stamm mit Akzent: reúno, prohíbo
ACCENT_OTHER = {"reunir": "reún", "prohibir": "prohíb", "aislar": "aísl", "rehusar": "rehús"}


def plain(s):
    """Ohne Akzente; ñ und ü bleiben."""
    return _nfc(
        "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn" or c in "\u0303\u0308")
    )


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def _change(stem, pair):
    a, b = pair
    i = stem.rfind(a)
    if i < 0:
        return stem
    if b[0] == "i" and len(b) == 2 and i == 0:
        b = "ye"  # errar → yerro
    if b == "ue" and i == 0:
        b = "hue"  # oler → huelo
    if b == "ue" and stem[i - 1 : i] == "g":
        b = "üe"  # avergonzar → avergüenzo
    return stem[:i] + b + stem[i + 1 :]


def _spell(stem, ending, end):
    """Rechtschreibung vor dem neuen Vokal: busqué, pagué, empecé, averigüé, cojo, sigo, venzo."""
    front = plain(ending[0]) in "ei"
    if end == "ar" and front:
        if stem.endswith("gu"):
            return stem[:-1] + "ü" + ending
        for a, b in (("c", "qu"), ("g", "gu"), ("z", "c")):
            if stem.endswith(a):
                return stem[: -len(a)] + b + ending
    if end != "ar" and not front:
        if stem.endswith("gu"):
            return stem[:-1] + ending
        if stem.endswith("qu"):
            return stem[:-2] + "c" + ending
        if stem.endswith("g"):
            return stem[:-1] + "j" + ending
        if stem.endswith("c"):
            return stem[:-1] + "z" + ending
    return stem + ending


def _base(inf):
    """(Vorsilbe, Regeln) für unregelmäßige Verben und ihre Ableitungen."""
    if inf in IRR:
        return "", IRR[inf]
    for b in DERIVE:
        if inf.endswith(b) and len(inf) > len(b):
            return inf[: -len(b)], IRR[b]
    return "", {}


def conjugate(inf, vt=None):
    """Alle Zeiten eines Verbs ohne Pronomen. vt: Stammwechsel aus dem Wörterbuch (e→ie, o→ue, e→i, u→ue)."""
    end = plain(inf[-2:])
    stem = inf[:-2]
    pre, irr = _base(inf)
    vt = irr.get("vt") or (vt if vt in STEM else VT.get(inf))
    has = irr.__contains__
    whole = lambda key: tuple(pre + f for f in irr[key])  # noqa: E731
    strong = _change(stem, STEM[vt]) if vt else stem  # betonter Stamm
    weak = _change(stem, WEAK[vt]) if vt in WEAK and end == "ir" and inf != "discernir" else stem
    if inf in ACCENT_IAR or (inf.endswith("uar") and not inf.endswith(("guar", "cuar"))):
        strong = stem[:-1] + {"i": "í", "u": "ú"}[stem[-1]]
    if inf in ACCENT_OTHER:
        strong = ACCENT_OTHER[inf]
    uir = inf.endswith("uir") and not inf.endswith(("guir", "quir"))
    y_stem = end != "ar" and stem[-1:] in tuple("aeo") and inf not in ("ver", "prever")
    soft = end != "ar" and stem.endswith(("ñ", "ll"))  # tiñó, bulló ohne i

    out = {}
    # Präsens
    if has("pres"):
        out["pres"] = whole("pres")
    else:
        p = [_spell(stem if k in (3, 4) else strong, e, end) for k, e in enumerate(END[end]["pres"])]
        if uir:
            p = [stem + "yo", stem + "yes", stem + "ye", stem + "imos", stem + "ís", stem + "yen"]
        elif has("yo"):
            p[0] = pre + irr["yo"]
        elif re.search(r"[aeiou]c[ei]r$", inf) and not vt and inf not in ("mecer",):
            p[0] = stem[:-1] + "zco"
        out["pres"] = tuple(p)
    # Subjuntivo: Stamm der yo-Form
    if has("subj"):
        out["subj"] = whole("subj")
    else:
        root = out["pres"][0][:-1]
        s = [root + e for e in END[end]["subj"]]
        if end == "ar" or strong != stem:
            use = lambda k: stem if k in (3, 4) and end != "ir" else weak if k in (3, 4) and vt else strong  # noqa: E731
            if inf in ACCENT_OTHER:
                use = lambda k: stem if k in (3, 4) else strong  # noqa: E731
            if not has("yo"):
                s = [_spell(use(k), e, end) for k, e in enumerate(END[end]["subj"])]
        out["subj"] = tuple(s)
    # Indefinido
    if has("indef"):
        out["indef"] = whole("indef")
    elif has("past") or inf.endswith("ducir"):
        st = pre + irr["past"] if has("past") else inf[:-3] + "j"
        p = [st + e for e in STRONG]
        if st.endswith("j"):
            p[5] = st + "eron"
        if st.endswith(("hic", "fic")):
            p[2] = st[:-1] + "zo"
        out["indef"] = tuple(p)
    else:
        p = [_spell(weak if k in (2, 5) else stem, e, end) for k, e in enumerate(END[end]["indef"])]
        if y_stem:
            p = [stem + "í", stem + "íste", stem + "yó", stem + "ímos", stem + "ísteis", stem + "yeron"]
        elif uir:
            p[2], p[5] = stem + "yó", stem + "yeron"
        elif soft:
            p[2], p[5] = weak + "ó", weak + "eron"
        out["indef"] = tuple(p)
    out["imperf"] = whole("imperf") if has("imperf") else tuple(stem + e for e in END[end]["imperf"])
    fut = pre + irr["fut"] if has("fut") else inf
    out["fut"] = tuple(fut + e for e in FUT)
    out["cond"] = tuple(fut + e for e in COND)
    st = out["indef"][5][:-3]  # tuvie-ron
    accent = st[:-1] + {"a": "á", "e": "é"}[st[-1]]
    out["subjimp"] = (st + "ra", st + "ras", st + "ra", accent + "ramos", st + "rais", st + "ran")
    # Gerundio, Partizip, Befehl
    if has("ger"):
        ger = pre + irr["ger"]
    elif end == "ar":
        ger = stem + "ando"
    else:
        ger = stem + "yendo" if y_stem or uir else weak + ("endo" if soft else "iendo")
    part = pre + irr["part"] if has("part") else stem + ("ado" if end == "ar" else "ído" if y_stem else "ido")
    tu = pre + irr["tu"] if has("tu") else out["pres"][2]
    if pre and has("tu") and irr["tu"] in ("ten", "ven", "pon"):  # mantén, prevén, supón
        tu = pre + {"ten": "tén", "ven": "vén", "pon": "pón"}[irr["tu"]]
    d = _nfc(inf[:-1] + "d")
    out["imp"] = (tu, out["subj"][2], d, out["subj"][5])
    out["ger"], out["part"] = ger, part
    return {k: v if isinstance(v, str) else tuple(_nfc(x) for x in v) for k, v in out.items()}


# ---------- Pronomen anhängen: levanta + te -> levántate ----------

ACUTE = str.maketrans("aeiou", "áéíóú")


def _nuclei(word):
    """Silbenkerne als (Position des tragenden Vokals). au, ie, ui … zählen einmal, í/ú trennen."""
    out = []
    i = 0
    vowels = "aeiouáéíóúü"
    while i < len(word):
        if word[i] not in vowels or (
            word[i] == "u" and word[i - 1 : i] in ("q", "g") and word[i + 1 : i + 2] in tuple("eiéí")
        ):
            i += 1
            continue
        j = i + 1
        while j < len(word) and word[j] in vowels and not _hiatus(word[j - 1], word[j]):
            j += 1
        group = word[i:j]
        k = next((x for x, c in enumerate(group) if c in "áéíóú"), None)
        if k is None:
            k = next((x for x, c in enumerate(group) if c in "aeo"), len(group) - 1)
        out.append(i + k)
        i = j
    return out


def _hiatus(a, b):
    strong = "aeoáéó"
    return (a in strong and b in strong) or a in "íú" or b in "íú"


def _stressed(word):
    """Position des betonten Vokals."""
    marked = [i for i, c in enumerate(word) if c in "áéíóú"]
    if marked:
        return marked[0]
    n = _nuclei(word)
    return n[-1] if len(n) == 1 or word[-1] not in "aeiouns" else n[-2]


def attach(form, pronouns):
    """Pronomen an Befehl, Infinitiv oder Gerundio hängen und den Akzent setzen, wenn die Betonung es verlangt."""
    if not pronouns:
        return form
    if form.endswith("d") and pronouns == "os" and form != "id":
        form = form[:-1]  # levantad + os -> levantaos, vestid + os -> vestíos
        if form.endswith("i"):
            return form[:-1] + "íos"
        return form + "os"
    at = _stressed(form)
    word = "".join(c for c in plain(form)) + pronouns
    if _stressed(word) != at:
        word = word[:at] + word[at].translate(ACUTE) + word[at + 1 :]
    return word


# ---------- ganze Tabelle mit Pronomen ----------

REFLEXIVE = ("me", "te", "se", "nos", "os", "se")
ONLY_THIRD = {"llover", "nevar", "gotear", "suceder", "atañer"}  # nur es-Formen


def table(verb, vt=None, rest="", neg=False):
    """Alle Zeiten eines Verbs oder einer Wendung mit Infinitiv: levantarse, tener prisa, pasarlo bien."""
    lo = "lo" if verb.endswith("rlo") else ""
    inf = verb[:-2] if lo else verb
    refl = inf.endswith("se")
    inf = inf[:-2] if refl else inf
    c = conjugate(inf, vt)
    tail = f" {rest}" if rest else ""
    no = "no " if neg else ""
    out = {}
    for t in TENSES:
        row = [
            f"{no}{REFLEXIVE[k] + ' ' if refl else ''}{lo + ' ' if lo else ''}{form}{tail}"
            for k, form in enumerate(c[t])
        ]
        out[t] = [row[k] if inf not in ONLY_THIRD or k == 2 else "" for k in range(6)]
    if inf not in ONLY_THIRD:
        pron = ("te", "se", "os", "se") if refl else ("",) * 4
        if neg:
            who = (1, 2, 4, 5)
            out["imp"] = [out["subj"][k] for k in who]
        else:
            out["imp"] = [attach(form, p + lo) + tail for form, p in zip(c["imp"], pron, strict=True)]
    haber = IRR["haber"]["pres"], tuple("hab" + e for e in END["er"]["imperf"])
    for t, aux in zip(("perf", "plusc"), haber, strict=True):  # he hablado, había hablado
        row = [
            f"{no}{REFLEXIVE[k] + ' ' if refl else ''}{lo + ' ' if lo else ''}{aux[k]} {c['part']}{tail}"
            for k in range(6)
        ]
        out[t] = [x if inf not in ONLY_THIRD or k == 2 else "" for k, x in enumerate(row)]
    out["ger"] = no + attach(c["ger"], ("se" if refl else "") + lo) + tail
    out["part"] = c["part"] + tail
    return out
