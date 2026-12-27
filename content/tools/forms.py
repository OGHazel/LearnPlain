"""Wortformen je Eintrag: als Tabelle für die Wortkarte und als flache Menge für Suche, Antippen und Bewertung.
Gemeinsam genutzt von build_forms.py (schreibt forms.json) und check_content.py (bekannte Wörter)."""

import re
import unicodedata

from conjugate import TENSES, attach, conjugate, plain, table


def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)


def tokens(s):
    return [t.lower() for t in TOKEN.findall(s)]


def clean(es):
    """Ohne den Zusatz in Klammern, der nur gleich geschriebene Einträge trennt."""
    return re.sub(r"\s*\([^)]*\)", "", es).strip()


def bare(es):
    return re.sub(r"^(el|la|los|las) ", "", es)


# ---------- Mehrzahl ----------

# Einzahl ohne Akzent, Mehrzahl mit (die Betonung bleibt, das Wort wird länger)
GAINS_ACCENT = {
    "joven": "jóvenes",
    "examen": "exámenes",
    "imagen": "imágenes",
    "orden": "órdenes",
    "origen": "orígenes",
    "margen": "márgenes",
    "volumen": "volúmenes",
    "resumen": "resúmenes",
    "dictamen": "dictámenes",
    "crimen": "crímenes",
    "virgen": "vírgenes",
    "abdomen": "abdómenes",
    "certamen": "certámenes",
    "gravamen": "gravámenes",
}
SPECIAL = {
    "régimen": "regímenes",
    "espécimen": "especímenes",
    "carácter": "caracteres",
    "jersey": "jerséis",
    "club": "clubes",
    "seller": "sellers",
    "guay": "guais",
    "wifi": "wifi",
}
# Lehnwörter und Beifügungen, die unverändert bleiben oder nur ein -s bekommen
FOREIGN_S = re.compile(r"[bcfghkmpqtvw]$|-in$")  # ticket -> tickets; ley -> leyes
INVARIANT = set("SIM límite extra base posventa invernadero dominó servicios vitae online web bici ficción".split())


def pluralize(w):
    """Mehrzahl eines Nomens oder Adjektivs: luz -> luces, canción -> canciones, lunes -> lunes."""
    low = w.lower()
    if low in GAINS_ACCENT:
        return GAINS_ACCENT[low]
    if low in SPECIAL:
        return SPECIAL[low]
    if len(w) > 1 and w.isupper():  # los DNI
        return w
    if re.search(r"[aeiouáéó]$", low):
        return w + "s"
    if re.search(r"[íú]$", low):  # iraní -> iraníes, champú -> champús
        return w + ("es" if low.endswith("í") else "s")
    if low.endswith("z"):
        return w[:-1] + "ces"
    if re.search(r"[áéíóú][ns]$", low):  # canción -> canciones, inglés -> ingleses
        stem = w[:-2] + plain(w[-2:])
        return w[:-2] + "íses" if low.endswith("ís") and low[-3:-2] in "aeou" else stem + "es"
    if low.endswith(("s", "x")):
        vowels = re.findall(r"[aeiouáéíóú]+", low)
        return w + "es" if len(vowels) == 1 else w  # mes -> meses, lunes -> lunes
    if FOREIGN_S.search(low):
        return w + "s"
    return w + "es"


STOP = {"de", "del", "a", "al", "con", "sin", "en", "por", "para", "y", "o", "contra", "entre", "sobre"}
# Einträge ohne sinnvolle Mehrzahl
NO_PLURAL = set(
    "estrés natación antelación medio_ambiente seguridad_social mala_fe buena_fe fe_publica semana_santa ano_nuevo "
    "por_ciento union_europea agencia_tributaria opinion_publica ciencia_ficcion que_viene pan_comido salud hambre sed "
    "gente internet correos urgencias bien_comun paz_mundial calentamiento_global subjuntivo voseo seseo "
    "cuenta_por_favor mas menos resto "
    # Eigenschaften und Stoffe
    "sinceridad futbol sal miel colesterol gluten humor electricidad ansiedad sostenibilidad publicidad privacidad "
    "durabilidad bienestar malestar creatividad felicidad honestidad lealtad disponibilidad confidencialidad "
    "exclusividad rentabilidad productividad igualdad precariedad estabilidad inseguridad solidaridad biodiversidad "
    "inmunidad causalidad idoneidad viabilidad accesibilidad compatibilidad portabilidad reparabilidad adaptabilidad "
    "gravedad diabetes adn pobreza riqueza paciencia dinero leche arroz basura informatica calor frio alegria_de_vivir "
    "ropa musica economia ecologia ciberseguridad tristeza belleza pereza cansancio aburrimiento reciclaje turismo "
    "racismo sexismo machismo feminismo desempleo paro trafico ruido_de_fondo oxigeno hidrogeno azufre energia_solar "
    "energia_eolica yoga ingles espanol aleman resistencia_a_antibioticos".split()
)
PLURAL_ARTICLE = {"el": "los", "la": "las", "los": "los", "las": "las"}


def plural_group(es, female=False):
    """„la visita guiada“ -> „las visitas guiadas“, „el seguro de viaje“ -> „los seguros de viaje“."""
    art, _, rest = es.partition(" ")
    words = rest.split()
    out, done = [], False
    for w in words:
        done = done or w in STOP
        out.append(w if done or (out and w in INVARIANT) else pluralize(w))
    return " ".join([PLURAL_ARTICLE["la" if female else art], *out])


def noun_table(w):
    es = clean(w["es"])
    art = es.split(" ")[0]
    if art not in PLURAL_ARTICLE:  # enero, Alemania, internet
        return {"sg": es}
    if art in ("los", "las"):
        out = {"pl": es}
    else:
        out = {"sg": es}
        proper = any(x[:1].isupper() for x in es.split()[1:]) and not es.split()[1].isupper()
        slug = re.sub(r"[^a-z]+", "_", strip_acc(bare(es)).lower()).strip("_")
        if w.get("pl"):
            out["pl"] = w["pl"]
        elif not proper and slug not in NO_PLURAL and not re.search(r"\b(pasad[oa]|que viene)$|^el que$", es):
            out["pl"] = plural_group(es, w.get("g") == "f")  # el agua -> las aguas
    if w.get("f"):
        f = w["f"] if w["f"].split(" ")[0] in PLURAL_ARTICLE else f"la {w['f']}"
        out["f"], out["fpl"] = f, plural_group(f)
    return out


# ---------- Adjektive ----------

ONE_FORM = {"cada", "gratis", "guay", "rosa", "naranja", "varios", "unos"}


def adj_table(w):
    m = clean(w["es"])
    if m in ("cada", "gratis"):
        return {"m": m, "f": m, "mpl": m, "fpl": m}
    if m in ("varios", "unos"):
        return {"mpl": m, "fpl": m[:-2] + "as"}
    f = w.get("f")
    if not f:
        if m.endswith("o"):
            f = m[:-1] + "a"
        elif re.search(r"[^aeiou](a|e|i|o)dor$|[aeiou]dor$|[aeiou]tor$|[áéíó]n$|[éó]s$", m) and m not in (
            "marrón",
            "afín",
            "cortés",
        ):
            f = plain(m) + "a"  # trabajador, alemán, inglés
        else:
            f = m
    return {"m": m, "f": f, "mpl": pluralize(m), "fpl": pluralize(f)}


# ---------- Verben und Wendungen ----------

NO_COMMAND = {"haber", "poder", "soler", "caber", "deber", "acabar de", "parecer", "costar", "gustar", "doler"}
DATIVE = ("me", "te", "le", "nos", "os", "les")
INF = re.compile(r"^(no )?((?:\w*(?:ar|er|ir|ír))(?:se|lo)?)(?: |$)")
NOT_INF = {"ayer"}
CELL = re.compile(r"\{([^}]+)\}")
PICK = re.compile(r"\[([^|\]]+)\|([^\]]+)\]")


def _pick(text, plural):
    return PICK.sub(lambda m: m[2 if plural else 1], text)


def _pattern_rows(pattern, vts):
    """Ein Muster aus wendungen.yaml in Formen: (Art, Liste). Arten: Zeit, imp oder dat."""
    cell = CELL.search(pattern)[1]
    fill = lambda form, pl=False: re.sub(r"\s+", " ", _pick(CELL.sub(lambda _: form, pattern), pl)).strip()  # noqa: E731
    if cell in ("a", "a:-1"):
        both = [(fill(d), fill(d, True)) for d in DATIVE]
        row = [a if a == b else f"{a} / {b}" for a, b in both]
        return "dat", [x if cell == "a" or k not in (0, 3) else "" for k, x in enumerate(row)]
    parts = cell.split(":")
    verb, spec = parts[0], parts[1:]
    refl = verb.endswith("se")
    inf = verb[:-2] if refl else verb
    if spec and re.fullmatch(r"imp(\+\w+)?", spec[0]):
        pron = spec[0].partition("+")[2]
        c = conjugate(inf, vts.get(inf))["imp"]
        own = ("te", "se", "os", "se") if refl else ("",) * 4
        return "imp", [fill(attach(f, o + pron), k > 1) for k, (f, o) in enumerate(zip(c, own, strict=True))]
    if spec and spec[0] == "neg":
        row = table(verb, vts.get(inf))["subj"]
        return "imp", [fill(row[k], k > 2) for k in (1, 2, 4, 5)]
    tense = spec[0] if spec and spec[0] in TENSES else "pres"
    row = table(verb, vts.get(inf))[tense]
    if "3" in spec:  # nur dritte Person
        return tense, ["", "", fill(row[2]), "", "", fill(row[5], True)]
    return tense, [fill(f, k > 2) if "-1" not in spec or k not in (0, 3) else "" for k, f in enumerate(row)]


class Phrases:
    """Regeln aus wendungen.yaml und die Stammwechsel aller Verben im Wörterbuch."""

    def __init__(self, doc=None, words=()):
        doc = doc or {}
        self.patterns = doc.get("muster", {})
        self.agree = doc.get("beigaben", {})
        self.third = set(doc.get("nur_dritte", []))
        self.vts = {}
        self.verbs = {re.sub("se$", "", clean(w["es"]).split(" ")[0]) for w in words if w["wt"] == "V"}
        for w in words:
            if w.get("vt") and w["wt"] == "V":
                self.vts[re.sub("se$", "", clean(w["es"]).split(" ")[0])] = w["vt"]


def phrase_table(w, rules):
    if w["id"] in rules.patterns:
        kind, row = _pattern_rows(rules.patterns[w["id"]], rules.vts)
        return {kind: row}
    es = clean(w["es"])
    m = INF.match(es)
    if not m or m[2] in NOT_INF:
        return None
    neg, verb = bool(m[1]), m[2]
    rest = re.sub(r"^\+ \w+$", "", es[m.end() :].strip())
    inf = re.sub(r"(se|lo)$", "", verb)
    out = table(verb, w.get("vt") or rules.vts.get(inf), rest, neg)
    if rest in rules.agree:
        for t in (*TENSES, "perf", "plusc"):
            out[t][3:] = [x.replace(rest, rules.agree[rest]) for x in out[t][3:]]
        out["imp"][2:] = [x.replace(rest, rules.agree[rest]) for x in out["imp"][2:]]
    if w["id"] in rules.third:
        for t in (*TENSES, "perf", "plusc"):
            out[t] = [x if k in (2, 5) else "" for k, x in enumerate(out[t])]
        out.pop("imp", None)
    if inf in NO_COMMAND:
        out.pop("imp", None)
    return out


def word_table(w, rules=None):
    """Tabelle der Formen eines Eintrags oder None, wenn sich nichts beugt."""
    rules = rules or Phrases()
    wt = w["wt"]
    if wt == "V":
        head, _, rest = clean(w["es"]).partition(" ")
        out = table(head, w.get("vt"), rest)
        if head in NO_COMMAND:
            del out["imp"]
        return out
    if wt == "N":
        return noun_table(w)
    if wt == "Adj":
        return adj_table(w)
    if w["id"] in rules.patterns:
        return phrase_table(w, rules)
    if re.match(r"(el|la|los|las) ", w["es"]):
        return noun_table(w)
    return phrase_table(w, rules)


def flat(tab):
    """Alle Formen einer Tabelle als Texte."""
    for v in (tab or {}).values():
        for x in [v] if isinstance(v, str) else v:
            yield from (y for y in x.split(" / ") if y)


def word_forms(w, rules=None):
    """Einzelne Wörter dieses Eintrags. Wendungen liefern nur ihre Grundform: „tener prisa“ soll nicht bei jedem
    „tengo“ auftauchen (ihre ganzen Formen stehen in phrase_forms)."""
    wt, es = w["wt"], clean(w["es"]).lower()
    out = {x.lower() for x in w.get("forms", [])}
    if wt == "V":
        head = es.split(" ")[0]
        inf = re.sub("se$", "", head)
        c = conjugate(inf, w.get("vt"))
        out |= {head, inf} | {f for v in c.values() for f in ([v] if isinstance(v, str) else v)}
        p = c["part"]  # Partizipien richten sich wie Adjektive: la ley fue aprobada
        out |= {p[:-1] + "a", p + "s", p[:-1] + "as"}
        if inf == "ir":
            out.add("vamos")
    elif wt in ("N", "Adj"):
        for f in flat(word_table(w)):
            out |= set(tokens(bare(f)))
        if wt == "Adj" and es in SHORT:
            out.add(SHORT[es])
    else:
        out |= set(tokens(es)) | set(tokens(w.get("f", "")))
    return {t for x in out for t in tokens(x)}


# Kurzformen vor dem Nomen: un buen día, el primer piso
SHORT = {
    "bueno": "buen",
    "malo": "mal",
    "grande": "gran",
    "primero": "primer",
    "tercero": "tercer",
    "alguno": "algún",
    "ninguno": "ningún",
}


def phrase_forms(w, rules):
    """Ganze Formen einer Wendung („tengo prisa“, „me gustan“) für die Suche."""
    if w["wt"] in ("V", "N", "Adj"):
        return set()
    out = {f.lower() for f in flat(word_table(w, rules)) if " " in f}
    m = INF.match(clean(w["es"]))
    inf = re.sub(r"(se|lo)$", "", m[2]) if m else ""
    if len(inf) > 2 and inf not in rules.verbs and w["id"] not in rules.patterns:
        # steht das Verb nur in dieser Wendung („referirse a“), führen auch seine einzelnen Formen hierher
        out |= word_forms({"wt": "V", "es": inf, "vt": w.get("vt") or rules.vts.get(inf)})
    return out
