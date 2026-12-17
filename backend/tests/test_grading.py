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
