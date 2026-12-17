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


# Unregelmäßige Verben: Zeiten, die hier stehen, ersetzen die regelmäßig erzeugten Formen (sonst
# entstünden „tení“ oder „hació“). Das Präsens kommt weiter aus fm= in words.txt. Abgeleitete Verben
# (mantener, suponer, prevenir …) bekommen die Formen ihres Grundverbs mit Vorsilbe.
def _w(s):
    return s.split()


IRR = {
    "ser": {
        "indef": _w("fui fuiste fue fuimos fuisteis fueron"),
        "imperf": _w("era eras era éramos erais eran"),
        "subj": _w("sea seas sea seamos seáis sean"),
        "subjimp": _w("fuera fueras fuera fuéramos fuerais fueran"),
        "imp": _w("sé sea sed sean"),
        "part": _w("sido siendo"),
    },
    "ir": {
        "indef": _w("fui fuiste fue fuimos fuisteis fueron"),
        "imperf": _w("iba ibas iba íbamos ibais iban"),
        "subj": _w("vaya vayas vaya vayamos vayáis vayan"),
        "subjimp": _w("fuera fueras fuera fuéramos fuerais fueran"),
        "imp": _w("ve vaya id vayan vamos"),
        "part": _w("ido yendo"),
    },
    "estar": {
        "indef": _w("estuve estuviste estuvo estuvimos estuvisteis estuvieron"),
        "subj": _w("esté estés esté estemos estéis estén"),
        "subjimp": _w("estuviera estuvieras estuviera estuviéramos estuvierais estuvieran"),
        "imp": _w("está esté estad estén"),
    },
    "tener": {
        "indef": _w("tuve tuviste tuvo tuvimos tuvisteis tuvieron"),
        "subj": _w("tenga tengas tenga tengamos tengáis tengan"),
        "subjimp": _w("tuviera tuvieras tuviera tuviéramos tuvierais tuvieran"),
        "imp": _w("ten tenga tened tengan"),
        "fut": "tendr",
    },
    "hacer": {
        "indef": _w("hice hiciste hizo hicimos hicisteis hicieron"),
        "subj": _w("haga hagas haga hagamos hagáis hagan"),
        "subjimp": _w("hiciera hicieras hiciera hiciéramos hicierais hicieran"),
        "imp": _w("haz haga haced hagan"),
        "part": _w("hecho haciendo"),
        "fut": "har",
    },
    "poder": {
        "indef": _w("pude pudiste pudo pudimos pudisteis pudieron"),
        "subj": _w("pueda puedas pueda podamos podáis puedan"),
        "subjimp": _w("pudiera pudieras pudiera pudiéramos pudierais pudieran"),
        "part": _w("podido pudiendo"),
        "fut": "podr",
    },
    "poner": {
        "indef": _w("puse pusiste puso pusimos pusisteis pusieron"),
        "subj": _w("ponga pongas ponga pongamos pongáis pongan"),
        "subjimp": _w("pusiera pusieras pusiera pusiéramos pusierais pusieran"),
        "imp": _w("pon ponga poned pongan"),
        "part": _w("puesto poniendo"),
        "fut": "pondr",
    },
    "venir": {
        "indef": _w("vine viniste vino vinimos vinisteis vinieron"),
        "subj": _w("venga vengas venga vengamos vengáis vengan"),
        "subjimp": _w("viniera vinieras viniera viniéramos vinierais vinieran"),
        "imp": _w("ven venga venid vengan"),
        "part": _w("venido viniendo"),
        "fut": "vendr",
    },
    "decir": {
        "indef": _w("dije dijiste dijo dijimos dijisteis dijeron"),
        "subj": _w("diga digas diga digamos digáis digan"),
        "subjimp": _w("dijera dijeras dijera dijéramos dijerais dijeran"),
        "imp": _w("di diga decid digan"),
        "part": _w("dicho diciendo"),
        "fut": "dir",
    },
    "dar": {
        "indef": _w("di diste dio dimos disteis dieron"),
        "subj": _w("dé des dé demos deis den"),
        "subjimp": _w("diera dieras diera diéramos dierais dieran"),
    },
    "ver": {
        "indef": _w("vi viste vio vimos visteis vieron"),
        "imperf": _w("veía veías veía veíamos veíais veían"),
        "subj": _w("vea veas vea veamos veáis vean"),
        "subjimp": _w("viera vieras viera viéramos vierais vieran"),
        "part": _w("visto viendo"),
    },
    "querer": {
        "indef": _w("quise quisiste quiso quisimos quisisteis quisieron"),
        "subj": _w("quiera quieras quiera queramos queráis quieran"),
        "subjimp": _w("quisiera quisieras quisiera quisiéramos quisierais quisieran"),
        "fut": "querr",
    },
    "saber": {
        "indef": _w("supe supiste supo supimos supisteis supieron"),
        "subj": _w("sepa sepas sepa sepamos sepáis sepan"),
        "subjimp": _w("supiera supieras supiera supiéramos supierais supieran"),
        "fut": "sabr",
    },
    "traer": {
        "indef": _w("traje trajiste trajo trajimos trajisteis trajeron"),
        "subj": _w("traiga traigas traiga traigamos traigáis traigan"),
        "subjimp": _w("trajera trajeras trajera trajéramos trajerais trajeran"),
        "part": _w("traído trayendo"),
    },
    "salir": {
        "subj": _w("salga salgas salga salgamos salgáis salgan"),
        "imp": _w("sal salga salid salgan"),
        "fut": "saldr",
    },
    "andar": {
        "indef": _w("anduve anduviste anduvo anduvimos anduvisteis anduvieron"),
        "subjimp": _w("anduviera anduvieras anduviera anduviéramos anduvierais anduvieran"),
    },
    "caber": {
        "indef": _w("cupe cupiste cupo cupimos cupisteis cupieron"),
        "fut": "cabr",
        "subj": _w("quepa quepas quepa quepamos quepáis quepan"),
    },
    "oír": {
        "indef": _w("oí oíste oyó oímos oísteis oyeron"),
        "subj": _w("oiga oigas oiga oigamos oigáis oigan"),
        "subjimp": _w("oyera oyeras oyera oyéramos oyerais oyeran"),
        "part": _w("oído oyendo"),
        "imp": _w("oye oiga oíd oigan"),
    },
    "valer": {"fut": "valdr", "subj": _w("valga valgas valga valgamos valgáis valgan")},
}
# nur unregelmäßiges Partizip
PART = {
    "abrir": "abierto",
    "escribir": "escrito",
    "volver": "vuelto",
    "romper": "roto",
    "morir": "muerto",
    "cubrir": "cubierto",
    "solver": "suelto",
    "imprimir": "impreso",
    "freír": "frito",
}
# Grundverben, deren Ableitungen mit Vorsilbe gleich gehen (nicht „ir“: sonst wäre jedes -ir-Verb betroffen)
DERIVE = (
    "tener",
    "poner",
    "venir",
    "hacer",
    "decir",
    "traer",
    "ver",
    "volver",
    "escribir",
    "cubrir",
    "solver",
    "abrir",
    "salir",
    "valer",
)


# einsilbige Formen bekommen mit Vorsilbe einen Akzent (vio → previó)
MIT_VORSILBE = {"vi": "ví", "vio": "vió"}


def _base(inf):
    """(Vorsilbe, Grundverb) für unregelmäßige Verben und ihre Ableitungen, sonst (None, None)."""
    if inf in IRR or inf in PART:
        return "", inf
    for b in sorted(DERIVE, key=len, reverse=True):
        if inf.endswith(b) and len(inf) > len(b):
            if b == "ver" and inf[: -len(b)] != "pre":  # mover, llover, atreverse sind keine Ableitungen von ver
                continue
            return inf[: -len(b)], b
    return None, None


def stem_change(stem, vt):
    m = {"e→ie": ("e", "ie"), "o→ue": ("o", "ue"), "e→i": ("e", "i"), "u→ue": ("u", "ue"), "o→u": ("o", "u")}.get(vt)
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
    if inf == "oír":
        end, stem = "ir", "o"
    if end not in END:
        return out | set(v.get("forms", []))
    vt = v.get("vt")
    pre, base = _base(inf)
    irr = IRR.get(base, {}) if base else {}
    # -ir mit Stammwechsel: e→i bzw. o→u in 3. Person Indefinido, Subj. imperfecto, Gerundium, nosotros/vosotros im Subj.
    weak = stem_change(stem, {"e→ie": "e→i", "e→i": "e→i", "o→ue": "o→u"}.get(vt, "")) if end == "ir" else stem
    vowel = end in ("er", "ir") and stem[-1:] in "aeo"  # leer, creer, caer; -uir hat eigene Regel unten
    for tense, ends in END[end].items():
        if tense in irr:
            out |= {pre + (MIT_VORSILBE.get(f, f) if pre else f) for f in irr[tense]}
            continue
        for k, e in enumerate(ends):
            s = stem
            if (
                vt in ("e→ie", "o→ue", "u→ue", "e→i")
                and tense in ("pres", "subj", "imp")
                and not (tense in ("pres", "subj") and k in (3, 4))
                and not (tense == "imp" and k == 2)
            ):
                s = stem_change(stem, vt)
            if weak != stem and (
                (tense == "indef" and k in (2, 5))
                or tense == "subjimp"
                or (tense == "subj" and k in (3, 4))
                or (tense == "part" and k == 1)
            ):
                s = weak
            if vowel and (tense in ("indef", "subjimp") or (tense == "part" and k == 1)) and e.startswith("i"):
                e = "y" + e[1:] if e[1:2] in ("e", "é", "ó") else "í" + e[1:]
            if vowel and tense == "part" and k == 0:
                e = "ído"
            out.add(orth(s, e, end))
    if inf.endswith("cer") and vt and not irr:  # cocer, torcer: cuezo, cueza, cozamos
        st = stem_change(stem, vt)[:-1] + "z"
        out |= {st + e for e in ("o", "a", "as", "an")} | {stem[:-1] + "z" + e for e in ("amos", "áis")}
    elif inf.endswith(("cer", "cir")) and stem[-2:-1] in ("a", "e", "o", "u") and not irr and base is None:
        st = stem[:-1] + "zc"  # ofrecer → ofrezco, ofrezca; conocer, parecer, producir
        out |= {st + e for e in ("o", "a", "as", "amos", "áis", "an")}
    if inf.endswith("ducir"):  # conducir → conduje, condujeron
        st = inf[:-3] + "j"
        out |= {st + e for e in ("e", "iste", "o", "imos", "isteis", "eron")}
        out |= {st + e for e in ("era", "eras", "era", "éramos", "erais", "eran")}
    if inf.endswith("uir") and not inf.endswith(("guir", "quir")):  # construir → construyo, construyó
        st = inf[:-2]
        out |= {st + "y" + e for e in ("o", "es", "e", "en", "a", "as", "amos", "áis", "an", "ó", "eron", "endo")}
        out |= {st + "y" + e for e in ("era", "eras", "éramos", "erais", "eran")}
    fut = irr.get("fut")
    root = pre + fut if fut else inf
    for e in FUT:
        out.add(root + e)
    for e in COND:
        out.add(root + e)
    pb = PART.get(base) if base else None
    if pb:
        out.add(pre + pb)
    out |= set(f.lower() for f in v.get("forms", []))
    # Partizipien werden wie Adjektive angeglichen (la ley fue aprobada, los coches están rotos)
    parts = {f for f in out if f.endswith(("ado", "ido", "ído"))} | {
        pre + p for p in (irr.get("part", [])[:1] + ([pb] if pb else []))
    }
    for f in parts:
        out |= {f[:-1] + "a", f + "s", f[:-1] + "as"}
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
