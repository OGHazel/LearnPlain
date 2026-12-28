"""Wortformen der Inhaltswerkzeuge (Aufgabe 10): Unregelmäßige Verben kennen alle Zeiten, nicht nur das
Präsens aus fm=. Davon hängen der Checker (nur bekannte Wörter) und die Suche im Vokabelheft ab."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "packages" / "spanisch" / "tools"
sys.path.insert(0, str(TOOLS))  # forms.py lädt conjugate.py aus demselben Ordner
_spec = importlib.util.spec_from_file_location("forms", TOOLS / "forms.py")
forms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(forms)


def verb(inf, fm=(), vt=None):
    return forms.word_forms({"id": inf, "es": inf, "wt": "V", "forms": list(fm), **({"vt": vt} if vt else {})})


@pytest.mark.parametrize(
    ("inf", "expected"),
    [
        ("tener", {"tuve", "tuvo", "tuvieron", "tendré", "tendría", "tenga", "tuviera", "ten"}),
        ("ir", {"fui", "fue", "fueron", "iba", "íbamos", "vaya", "fuera", "yendo", "ido"}),
        ("ser", {"fui", "fue", "era", "éramos", "sea", "fuera", "sido"}),
        ("estar", {"estuve", "estuvo", "esté", "estuviera"}),
        ("hacer", {"hice", "hizo", "hicieron", "haré", "haga", "hecho", "haz"}),
        ("decir", {"dije", "dijo", "dijeron", "diré", "diga", "dicho", "diciendo", "di"}),
        ("poder", {"pude", "pudo", "podré", "pueda", "pudiera", "pudiendo"}),
        ("ver", {"vi", "vio", "veía", "vea", "visto"}),
        ("escribir", {"escrito"}),
        ("volver", {"vuelto"}),
    ],
)
def test_irregular_verbs_know_all_tenses(inf, expected):
    assert expected <= verb(inf)


def test_no_wrong_regular_forms_for_irregular_stems():
    assert not {"tení", "tenió", "tena"} & verb("tener")
    assert not {"hací", "hació", "haca"} & verb("hacer")


def test_derived_verbs_follow_their_base():
    assert {"mantuve", "mantendré", "mantenga"} <= verb("mantener")
    assert {"supuse", "supuesto"} <= verb("suponer")
    assert {"devuelto"} <= verb("devolver") and {"descrito"} <= verb("describir")


def test_ducir_and_uir_verbs():
    assert {"conduje", "condujeron"} <= verb("conducir")
    assert {"construyo", "construyó", "construyeron", "construya", "construyera", "construido"} <= verb("construir")
    assert "construído" not in verb("construir")


@pytest.mark.parametrize(
    ("inf", "vt", "expected"),
    [
        ("pedir", "e→i", {"pidió", "pidieron", "pidiera", "pidiendo"}),
        ("dormir", "o→ue", {"durmió", "durmieron", "durmiendo"}),
        ("sentir", "e→ie", {"sintió", "sintieron", "sintiendo"}),
        ("leer", None, {"leyó", "leyeron", "leyendo", "leyéramos", "leyera"}),
        ("creer", None, {"creyó", "creyeron"}),
    ],
)
def test_regular_patterns_in_the_past(inf, vt, expected):
    assert expected <= verb(inf, vt=vt)


def test_participles_agree_like_adjectives():
    """Passiv und Zustand (fue aprobada, están rotos) brauchen Partizipien in allen vier Formen."""
    assert {"aprobado", "aprobada", "aprobados", "aprobadas"} <= verb("aprobar")
    assert {"escrita", "escritos"} <= verb("escribir") and {"hecha", "hechas"} <= verb("hacer")


def test_zc_verbs():
    """ofrecer, conocer, producir: yo-Form und Subjuntivo mit zc."""
    assert {"ofrezco", "ofrezca", "ofrezcan"} <= verb("ofrecer")
    assert {"conozco", "conozcamos"} <= verb("conocer") and {"produzco", "produzca"} <= verb("producir")
    assert "hazca" not in verb("hacer")


def test_verbs_ending_in_ver_are_not_derived_from_ver():
    """Review Aufgabe 10: mover, remover, promover, llover, atreverse wurden als Ableitungen von ver behandelt."""
    assert {"movió", "movía", "movido", "mueva"} <= verb("mover", vt="o→ue")
    assert {"removió", "removía"} <= verb("remover", vt="o→ue") and "llovido" in verb("llover", vt="o→ue")
    assert {"atrevió", "atrevía"} <= verb("atreverse")
    assert not {"movea", "moveía", "movisto"} & verb("mover", vt="o→ue")


def test_prever_and_cocer():
    assert {"previó", "prevea", "previsto"} <= verb("prever") and "previo" not in verb("prever")
    assert {"cuezo", "cueza", "cozamos"} <= verb("cocer", vt="o→ue") and not {"cozco", "cozca"} & verb(
        "cocer", vt="o→ue"
    )


# ---------- Aufgabe 14: Tabellen für die Wortkarte ----------

import conjugate  # noqa: E402  (liegt bei den Inhaltswerkzeugen)

FORMS = json.loads((TOOLS.parent / "forms.json").read_text(encoding="utf-8"))


def table(wid):
    return FORMS[wid]["table"]


@pytest.mark.parametrize(
    ("inf", "vt", "tense", "row"),
    [
        ("hablar", None, "pres", "hablo hablas habla hablamos habláis hablan"),
        ("seguir", "e→i", "indef", "seguí seguiste siguió seguimos seguisteis siguieron"),
        ("satisfacer", None, "indef", "satisfice satisficiste satisfizo satisficimos satisficisteis satisficieron"),
        ("adquirir", "i→ie", "pres", "adquiero adquieres adquiere adquirimos adquirís adquieren"),
        ("dormir", "o→ue", "subj", "duerma duermas duerma durmamos durmáis duerman"),
        ("buscar", None, "subj", "busque busques busque busquemos busquéis busquen"),
        ("empezar", "e→ie", "subj", "empiece empieces empiece empecemos empecéis empiecen"),
        ("construir", None, "pres", "construyo construyes construye construimos construís construyen"),
        ("traducir", None, "subjimp", "tradujera tradujeras tradujera tradujéramos tradujerais tradujeran"),
        ("enviar", None, "pres", "envío envías envía enviamos enviáis envían"),
        ("reunir", None, "pres", "reúno reúnes reúne reunimos reunís reúnen"),
        ("conocer", None, "subj", "conozca conozcas conozca conozcamos conozcáis conozcan"),
        ("salir", None, "fut", "saldré saldrás saldrá saldremos saldréis saldrán"),
        ("coger", None, "pres", "cojo coges coge cogemos cogéis cogen"),
        ("mantener", None, "imp", "mantén mantenga mantened mantengan"),
    ],
)
def test_conjugation(inf, vt, tense, row):
    assert " ".join(conjugate.conjugate(inf, vt)[tense]) == row


@pytest.mark.parametrize(
    ("form", "pron", "expected"),
    [
        ("levanta", "te", "levántate"),
        ("pon", "te", "ponte"),
        ("di", "melo", "dímelo"),
        ("levantad", "os", "levantaos"),
        ("vestid", "os", "vestíos"),
        ("id", "os", "idos"),
        ("quejando", "se", "quejándose"),
        ("averigüe", "se", "averígüese"),
        ("esté", "se", "estese"),
    ],
)
def test_attached_pronouns_get_their_accent(form, pron, expected):
    assert conjugate.attach(form, pron) == expected


def test_reflexive_and_phrases_are_inflected_as_a_whole():
    assert table("levantarse")["pres"][:2] == ["me levanto", "te levantas"]
    assert table("tener_prisa")["indef"][5] == "tuvieron prisa"
    assert table("de_donde_eres")["pres"] == [f"de dónde {f}" for f in "soy eres es somos sois son".split()]
    assert table("me_gusta")["dat"][2] == "le gusta / le gustan"
    assert table("no_te_preocupes")["imp"][1] == "no se preocupe"


@pytest.mark.parametrize(
    ("wid", "plural"),
    [
        ("luz", "las luces"),
        ("lunes", "los lunes"),
        ("examen", "los exámenes"),
        ("autobus", "los autobuses"),
        ("agua", "las aguas"),
        ("visita_guiada", "las visitas guiadas"),
        ("seguro_de_viaje", "los seguros de viaje"),
        ("tarjeta_sanitaria", "las tarjetas sanitarias"),
    ],
)
def test_plural_of_nouns(wid, plural):
    assert table(wid)["pl"] == plural


def test_adjectives_have_four_forms():
    assert table("aleman_adj" if "aleman_adj" in FORMS else "aleman") == {
        "m": "alemán", "f": "alemana", "mpl": "alemanes", "fpl": "alemanas",
    }  # fmt: skip
    assert table("feliz")["mpl"] == "felices" and table("grande")["f"] == "grande"
    assert table("trabajador")["fpl"] == "trabajadoras"


def test_no_invented_forms():
    """Diese standen bis Aufgabe 14 im Formenverzeichnis."""
    flat = {f for v in FORMS.values() for f in v["flat"]}
    assert not flat & {"teno", "tene", "tenen", "semos", "sen", "alemánes", "ingléses", "felizes", "ojoses", "obteno"}


def test_every_word_in_the_texts_is_in_the_dictionary():
    """Wer ein Wort antippt, soll eine Bedeutung sehen: Lektionen, Szenarien, Lesetexte, Beispielsätze."""
    import re

    root = TOOLS.parent
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    known = {f for v in FORMS.values() for f in v["flat"]} | set(read(root / "glossary.json")["func"])
    known |= {conjugate.plain(f) for f in known}
    seen, names = set(), set()

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str) and key in ("es", "text", "model", "parrot"):
            seen.update(re.findall(r"[a-záéíóúüñ]+", node.split("|")[0].lower()))

    for c in read(root / "clusters.json")["clusters"]:
        folder = root / c["id"]
        for name in ("lessons", "scenarios", "texts"):
            walk(read(folder / f"{name}.json"))
        names |= {x for n in read(folder / "texts.json").get("names", []) for x in n.lower().split()}

    def ok(w):
        for _ in range(3):
            if w in known or conjugate.plain(w) in known:
                return True
            short = re.sub(r"(me|te|se|le|lo|la|nos|os|les|los|las)$", "", w)
            if short == w:
                return False
            w = short
        return False

    missing = sorted(w for w in seen - names if len(w) > 1 and not ok(w))
    # Eigennamen, Lautschrift und Eigenbegriffe der Fallas, die im Lesetext erklärt werden
    allowed = {"barcelona", "luis", "italia", "sagunto", "pilates", "spinning", "juan", "lucas", "lisboa", "nuria"}
    allowed |= {"crem", "ninot", "masclet", "indultado", "irene", "iván", "sofía", "jajaja", "pepa", "laia"}
    allowed |= {"sh", "valeria"}
    assert set(missing) <= allowed, sorted(set(missing) - allowed)
