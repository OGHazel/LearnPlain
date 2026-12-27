"""Bewertung getippter Antworten: Akzente und kleine Tippfehler werden toleriert, echte andere Formen nicht."""

import pytest

from apps.learning.services import grading


@pytest.mark.parametrize(
    "raw,accepted,accent,expect",
    [
        ("cómo", ["cómo", "como"], "cómo", {"ok": True, "accent": False, "near": False}),
        ("como", ["cómo"], None, {"ok": True, "accent": True, "near": False}),
        ("  ¿Cómo?  ", ["cómo"], None, {"ok": True, "accent": False, "near": False}),
        ("ciudat", ["ciudad"], None, {"ok": True, "accent": True, "near": True}),
        ("ciudades", ["ciudad"], None, {"ok": False}),
        ("el", ["la"], None, {"ok": False}),  # zu kurz für Tippfehler-Toleranz
        ("trabajamso", ["trabajamos"], None, {"ok": True, "near": True}),
    ],
)
def test_check_text(raw, accepted, accent, expect):
    r = grading.check_text(raw, accepted, accent)
    assert {k: r[k] for k in expect} == expect
    assert r["exact"] == (accent or accepted[0])


def test_real_other_form_is_not_a_typo():
    r = grading.check_text("hablo", ["habla"], None, is_word=lambda w: w in {"hablo", "habla"})
    assert r["ok"] is False


def test_empty_answer():
    """Leer (auch nur Leerzeichen oder Satzzeichen) ist falsch, nie None (None führte zu Serverfehler 500)."""
    for raw in ("   ", "¿?", ""):
        assert grading.check_text(raw, ["la"], None)["ok"] is False


def test_requirements_of_writing():
    w = {
        "minSent": 2,
        "req": [
            {"label": "hay", "re": r"\bhay\b"},
            {"label": "kein yo", "re": r"\byo\b", "neg": True},
            {"label": "2 Fragen", "re": "¿", "min": 2},
        ],
    }
    checks = grading.writing_checks(w, "Hay un bar. ¿Dónde? ¿Cuándo?")
    assert [c["ok"] for c in checks] == [True, True, True, True]
    assert checks[0]["label"].startswith("2+ Sätze")
    checks = grading.writing_checks(w, "Yo tengo un bar.")
    assert [c["ok"] for c in checks] == [False, False, False, False]


# ---------- Aufgabe 17: Richtiges nicht mehr ablehnen, Falsches nicht als Tippfehler durchwinken ----------


@pytest.mark.parametrize(
    ("raw", "accepted"),
    [
        ("tengo 30 años", "tengo treinta años"),
        ("tengo treinta años", "tengo 30 años"),
        ("tengo 35 años", "tengo treinta y cinco años"),
        ("el 12 de mayo", "el doce de mayo"),
        ("más de 600 euros", "más de seiscientos euros"),
        ("yo no trabajo", "no trabajo"),
        ("yo estoy cansado", "estoy cansado"),
        ("nosotros abrimos", "abrimos"),
        ("ellas cocinan", "cocinan"),
        ("yo me levanto", "me levanto"),
        ("¿tú quieres venir?", "¿quieres venir?"),
        ("quería que pagásemos", "quería que pagáramos"),
        ("si hubiese tiempo", "si hubiera tiempo"),
        ("fuese", "fuera"),
        ("si tuviera dinero, compraría el piso", "si tuviera dinero compraría el piso"),
    ],
)
def test_equal_answers_are_simply_right(raw, accepted):
    r = grading.check_text(raw, [accepted])
    assert (r["ok"], r["accent"], r["near"]) == (True, False, False)


@pytest.mark.parametrize(
    ("raw", "accepted"),
    [
        ("30", "treinta"),  # Zahlwort ist gefragt
        ("35", "treinta y cinco"),
        ("tengo 20 años", "tengo treinta años"),
        ("más de 700 euros", "más de 600 euros"),  # war bisher ein „Tippfehler“
        ("tú no trabajo", "no trabajo"),
        ("yo trabajamos", "trabajamos"),
        ("ellos trabaja", "trabaja"),
        ("yo", "yo no"),
        ("pase", "para"),
    ],
)
def test_wrong_answers_stay_wrong(raw, accepted):
    assert grading.check_text(raw, [accepted])["ok"] is False


def test_wrong_form_in_a_sentence_is_not_a_typo():
    """„es“ statt „sea“ liegt zwei Buchstaben daneben und galt im langen Satz als Tippfehler."""
    forms = {"no", "creo", "que", "es", "sea", "buena", "idea", "viajé", "a", "italia"}
    ok = lambda raw, a: grading.check_text(raw, [a], None, is_word=lambda w: w in forms)["ok"]  # noqa: E731
    assert ok("no creo que es buena idea", "no creo que sea buena idea") is False
    assert ok("viajé italia", "viajé a italia") is False  # fehlende Präposition
    assert ok("no creo que sea buena idae", "no creo que sea buena idea") is True
    assert ok("nocreo que sea buena idea", "no creo que sea buena idea") is True


def test_wrong_verb_form_is_never_a_typo(db):
    """Review Aufgabe 17: „comió“ statt „comía“ galt als Tippfehler, weil die Wortprüfung nur die Fassung ohne
    Akzente sah. Jede andere Form desselben Worts muss in jeder Tippaufgabe falsch bleiben."""
    from collections import defaultdict

    from apps.content.services import catalog

    forms: dict[str, set[str]] = defaultdict(set)
    ids = catalog._forms(catalog.version())
    for f, wids in ids.items():
        for wid in wids:
            forms[wid].add(f)
    same = lambda a, b: grading.strip_accents(grading._canon(a)) == grading.strip_accents(grading._canon(b))  # noqa: E731
    bad, checked = [], 0
    for L in catalog.lessons() + catalog.checks():
        for x in L.get("type", []):
            for f in {f for a in x["a"] for wid in ids.get(a.lower(), []) for f in forms[wid]}:
                if any(same(f, a) for a in x["a"]):  # nur Akzent oder -se/-ra anders
                    continue
                checked += 1
                if grading.check_text(f, x["a"], x.get("accent"), catalog.is_word_form)["ok"]:
                    bad.append((L["id"], x["s"], x["a"][0], f))
    assert checked > 1000 and bad == []


@pytest.mark.parametrize(
    ("raw", "accepted"),
    [
        ("comió", "comía"),
        ("comio", "comía"),  # falsche Zeit, Akzent dazu vergessen
        ("regrese", "regresa"),
        ("ayer comía paella", "ayer comió paella"),
    ],
)
def test_wrong_tense_examples(db, raw, accepted):
    from apps.content.services import catalog

    assert grading.check_text(raw, [accepted], None, catalog.is_word_form)["ok"] is False
    assert grading.check_text("comáa", ["comía"], None, catalog.is_word_form)["near"] is True  # echter Vertipper
