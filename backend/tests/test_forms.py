"""Wortformen der Inhaltswerkzeuge (Aufgabe 10): Unregelmäßige Verben kennen alle Zeiten, nicht nur das
Präsens aus fm=. Davon hängen der Checker (nur bekannte Wörter) und die Suche im Vokabelheft ab."""

import importlib.util
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "content" / "tools"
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


# ---------- Konjugationstabelle für die Slotmaschine (Aufgabe 14) ----------

import json  # noqa: E402

CONTENT = TOOLS.parent
VERBS = {
    w["id"]: w
    for c in json.loads((CONTENT / "clusters.json").read_text(encoding="utf-8"))["clusters"]
    if (CONTENT / c["id"] / "words.json").exists()
    for w in json.loads((CONTENT / c["id"] / "words.json").read_text(encoding="utf-8"))
    if w["wt"] == "V"
}


@pytest.mark.parametrize(
    ("inf", "tense", "expected"),
    [
        ("hablar", "pres", ["hablo", "hablas", "habla", "hablamos", "habláis", "hablan"]),
        ("tener", "pres", ["tengo", "tienes", "tiene", "tenemos", "tenéis", "tienen"]),
        ("tener", "subj", ["tenga", "tengas", "tenga", "tengamos", "tengáis", "tengan"]),
        ("pensar", "subj", ["piense", "pienses", "piense", "pensemos", "penséis", "piensen"]),
        ("dormir", "subj", ["duerma", "duermas", "duerma", "durmamos", "durmáis", "duerman"]),
        ("pagar", "indef", ["pagué", "pagaste", "pagó", "pagamos", "pagasteis", "pagaron"]),
        ("leer", "indef", ["leí", "leíste", "leyó", "leímos", "leísteis", "leyeron"]),
        ("hablar", "subj_impf", ["hablara", "hablaras", "hablara", "habláramos", "hablarais", "hablaran"]),
        ("tener", "subj_impf", ["tuviera", "tuvieras", "tuviera", "tuviéramos", "tuvierais", "tuvieran"]),
        ("tener", "fut", ["tendré", "tendrás", "tendrá", "tendremos", "tendréis", "tendrán"]),
        ("hablar", "impf", ["hablaba", "hablabas", "hablaba", "hablábamos", "hablabais", "hablaban"]),
        ("hablar", "imp", [None, "habla", "hable", None, "hablad", "hablen"]),
        ("tener", "imp", [None, "ten", "tenga", None, "tened", "tengan"]),
        ("tener", "imp_neg", [None, "no tengas", "no tenga", None, "no tengáis", "no tengan"]),
        ("hacer", "perf", ["he hecho", "has hecho", "ha hecho", "hemos hecho", "habéis hecho", "han hecho"]),
        ("vivir", "plusc", ["había vivido", "habías vivido", "había vivido", "habíamos vivido", "habíais vivido", "habían vivido"]),
        ("leer", "ger", ["estoy leyendo", "estás leyendo", "está leyendo", "estamos leyendo", "estáis leyendo", "están leyendo"]),
    ],
)
def test_conj_table(inf, tense, expected):
    assert forms.conj_table(VERBS[inf])[tense] == expected


def test_conj_table_fits_known_forms_for_most_verbs():
    """Die Tabelle nimmt nur Formen, die auch der Checker kennt. Passt etwas nicht, fällt das Verb
    aus der Slotmaschine heraus (None) – das darf nur wenige treffen."""
    tables = {i: forms.conj_table(v) for i, v in VERBS.items()}
    for i, t in tables.items():
        if t:
            single = {f for row in t.values() for f in row if f and " " not in f}
            assert single <= forms.verb_forms(VERBS[i]), i
    plain = [i for i, v in VERBS.items() if not v["es"].split(" ")[0].endswith("se") and " " not in v["es"].strip()]
    assert sum(tables[i] is not None for i in plain) >= 0.95 * len(plain)  # reflexive Verben bewusst nicht
