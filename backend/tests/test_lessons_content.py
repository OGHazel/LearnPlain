"""Lektionen und Einstufung als Inhalt: Builder, Checker und Import."""

import importlib.util
import shutil
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from apps.content.services import catalog

CONTENT = Path(__file__).resolve().parents[2] / "packages" / "spanisch"
TOOLS = CONTENT / "tools"


def load_tool(name):
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- Theorie: Markdown -> Blöcke ----------


def test_theory_markdown_to_blocks():
    b = load_tool("build_lessons")
    blocks = b.theory_blocks(
        "**Fett** und *kursiv* <script>x</script>\n\n"
        "| | m | f |\n|---|---|---|\n| bestimmt | el | la |\n\n"
        "> **Kontrast:** anders"
    )
    assert blocks[0] == {"t": "p", "c": [["b", "Fett"], ["", " und "], ["i", "kursiv"], ["", " <script>x</script>"]]}
    assert blocks[1]["t"] == "table" and blocks[1]["head"] == [[], [["", "m"]], [["", "f"]]]
    assert blocks[1]["rows"] == [[[["", "bestimmt"]], [["", "el"]], [["", "la"]]]]
    assert blocks[2] == {"t": "note", "c": [["b", "Kontrast:"], ["", " anders"]]}


# ---------- Checker ----------


@pytest.fixture
def content_copy(tmp_path):
    dst = tmp_path / "content"
    shutil.copytree(CONTENT, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def run_checker(root, cluster="A1-K1"):
    r = subprocess.run(
        [sys.executable, str(TOOLS / "check_content.py"), cluster],
        env={"CONTENT_ROOT": str(root), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    return r.stdout + r.stderr


def edit_lesson(root, change, cluster="A1-K1"):
    p = root / cluster / "lessons.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    change(doc["lessons"][0])
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(TOOLS / "build_lessons.py"), cluster],
        env={"CONTENT_ROOT": str(root)},
        check=True,
        capture_output=True,
    )


def test_real_lessons_have_no_errors():
    out = run_checker(CONTENT, "A1-K1")
    assert " 0 Fehler" in out.splitlines()[-1] or out.splitlines()[-1].startswith("0 Fehler"), out[-2000:]
    for cl in ("A1-K2", "A1-K3", "A1-K4"):
        assert run_checker(CONTENT, cl).splitlines()[-1].startswith("0 Fehler")


@pytest.mark.parametrize(
    "change,message",
    [
        (lambda L: L["choice"][0].update(s="mesa ___ grande y xilofón"), "unbekannte Wörter: xilofón"),
        (lambda L: L["choice"][0].update(code="XYZ"), "unbekannter Code XYZ"),
        (lambda L: L["choice"][0].update(a=5), "Lösung zeigt auf keine Option"),
        (lambda L: L["write"]["req"][0].update(re=r"\bnunca\b"), "passt nicht auf die Musterlösung"),
        (lambda L: L["words"].append("gibtsnicht"), "unbekannte Wort-ID gibtsnicht"),
        (lambda L: L["type"][0].update(a=["la cocina (cocina)"]), "Klammerzusatz in der Lösung"),
    ],
)
def test_checker_finds_lesson_errors(content_copy, change, message):
    edit_lesson(content_copy, change)
    out = run_checker(content_copy)
    assert message in out, out[-2000:]


def test_checker_placement_needs_known_lesson(content_copy):
    p = content_copy / "placement.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["items"][0]["lesson"] = "L99"
    p.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(TOOLS / "build_lessons.py"), "--placement"],
        env={"CONTENT_ROOT": str(content_copy)},
        check=True,
        capture_output=True,
    )
    assert "Einstufung: Lektion L99 gibt es nicht" in run_checker(content_copy)


def test_checker_finds_wrong_article(content_copy):
    """Regression Aufgabe 17: „el bandeja“ und „la derechos de autor“ standen im Wörterbuch."""
    p = content_copy / "A1-K1" / "words.json"
    words = json.loads(p.read_text(encoding="utf-8"))
    mesa = next(w for w in words if w["es"] == "la mesa")
    mesa.update(es="el mesa", g="m")
    next(w for w in words if w["es"] == "la naranja").update(es="la naranjas")
    p.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    out = run_checker(content_copy)
    assert "„el mesa“: Endung spricht für la" in out and "„la naranjas“: Mehrzahl braucht los oder las" in out


def test_checker_placement_needs_three_questions(content_copy):
    """Eine Lektion gilt ab zwei richtigen von drei Antworten als erkannt."""
    p = content_copy / "placement.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["items"] = doc["items"][1:]
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert "Einstufung: Lektion L01 braucht 3 Fragen, hat 2" in run_checker(content_copy)


def test_checker_placement_needs_three_options(content_copy):
    """Mit zwei Antworten bekommt eine Lektion geschenkt, wer nur rät (Chance 50 %)."""
    p = content_copy / "placement.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["items"][0]["o"] = doc["items"][0]["o"][:2]
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert "braucht 3 verschiedene Antworten" in run_checker(content_copy)


def test_checker_placement_needs_question_per_lesson(content_copy):
    p = content_copy / "placement.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["items"] = [it for it in doc["items"] if it["lesson"] != "L04"]
    p.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(TOOLS / "build_lessons.py"), "--placement"],
        env={"CONTENT_ROOT": str(content_copy)},
        check=True,
        capture_output=True,
    )
    assert "Einstufung: keine Frage für Lektion L04" in run_checker(content_copy)


# ---------- Import ----------


def test_lessons_imported_in_course_order(db):
    # Aufgabe 10: statt der festen Liste der ersten 7 Lektionen die Regel dahinter – fortlaufende IDs,
    # Reihenfolge nach Cluster (wie clusters.json) und darin nach Grammatikblock
    # IDs bleiben stabil (Lernstände hängen daran): eine nachträglich eingefügte Lektion bekommt die nächste
    # freie Nummer und steht trotzdem an ihrer Stelle im Kurs – L38 „Zahlen, Uhrzeit, Datum“ nach L02
    ls = catalog.lessons()
    ids = [x["id"] for x in ls]
    assert sorted(ids) == [f"L{i:02d}" for i in range(1, len(ls) + 1)]
    order = [c["id"] for c in json.loads((CONTENT / "clusters.json").read_text("utf-8"))["clusters"]]
    keys = [(order.index(x["cluster"]), x["block"]) for x in ls]
    assert keys == sorted(keys)
    assert ids[:4] == ["L01", "L02", "L38", "L03"]
    assert [(x["cluster"], x["block"]) for x in ls[:8]] == [
        ("A1-K1", 0),
        ("A1-K1", 0),
        ("A1-K1", 1),
        ("A1-K2", 0),
        ("A1-K2", 1),
        ("A1-K3", 0),
        ("A1-K3", 1),
        ("A1-K4", 0),
    ]
    l1 = catalog.lesson("L01")
    assert l1["title"] == "Artikel und Genus" and l1["choice"] and l1["theory"][0]["t"] in ("p", "table", "note")
    assert all(w in catalog.words() for w in l1["words"])


def test_placement_and_check_imported(db):
    items = catalog.placement()
    # drei Fragen je Lektion, mit stabilen IDs
    # Aufgabe 10: für jede Lektion (nicht nur die ersten 7)
    assert [x["lesson"] for x in items] == [L["id"] for L in catalog.lessons() for _ in range(3)]
    assert [x["id"] for x in items[:4]] == ["L01-1", "L01-2", "L01-3", "L02-1"]
    chk = catalog.check("C01")
    a1 = [L["id"] for L in catalog.lessons() if L["cluster"].startswith("A1-")]  # Nachprüfung über ganz A1
    assert chk["covers"] == a1 and chk["choice"] and chk["write"]["req"]


# ---------- Lesetexte (Aufgabe 9: werden als Einheit „Lesen“ gezeigt) ----------


def edit_read_text(root, change, cluster="A1-K1"):
    p = root / cluster / "texts.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    change(next(t for t in doc["texts"] if t["kind"] == "read"))
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize(
    ("change", "msg"),
    [
        (lambda t: t.update(questions=[]), "Lesetext ohne Fragen"),
        (lambda t: t["questions"][0].update(a=7), "Lösung zeigt auf keine Option"),
        (lambda t: t["questions"][0].update(o=["29", "29", "39"]), "doppelte Option"),
    ],
)
def test_checker_rejects_broken_reading(content_copy, change, msg):
    edit_read_text(content_copy, change)
    out = run_checker(content_copy)
    assert msg in out and not out.splitlines()[-1].startswith("0 Fehler"), out[-1500:]


# ---------- Beobachten: Ziele müssen antippbar sein (Aufgabe 10) ----------


@pytest.mark.parametrize(
    ("targets", "msg"),
    [
        (["Por una parte"], "Beobachten-Ziel"),  # Wortgruppe: die App vergleicht Wort für Wort
        (["Mesa"], "Beobachten-Ziel"),  # Großschreibung: die App vergleicht kleingeschrieben
        (["zzz"], "Beobachten-Ziel"),  # kommt im Text nicht vor
    ],
)
def test_checker_rejects_notice_targets_the_app_cannot_mark(content_copy, targets, msg):
    edit_lesson(content_copy, lambda L: L["notice"].update(targets=targets))
    out = run_checker(content_copy)
    assert msg in out and not out.splitlines()[-1].startswith("0 Fehler"), out[-1500:]


def test_every_grammar_block_has_a_lesson(db):
    """Aufgabe 10: Zu jedem Grammatikblock jedes Clusters (clusters.json) gibt es mindestens eine Lektion."""
    clusters = json.loads((CONTENT / "clusters.json").read_text("utf-8"))["clusters"]
    have = {(L["cluster"], L["block"]) for L in catalog.lessons()}
    missing = [(c["id"], b) for c in clusters for b in range(len(c["blocks"])) if (c["id"], b) not in have]
    assert not missing, missing


def test_scenario_without_reading_keeps_four_units(content_copy):
    """Ohne Lesetext hängt der Builder keine Einheit „Lesen“ an (Aufgabe 9). Seit Aufgabe 10 hat jedes Szenario
    einen Text, darum wird der Fall an einer Kopie der Inhalte geprüft."""
    p = content_copy / "A1-K2" / "texts.json"
    d = json.loads(p.read_text("utf-8"))
    d["texts"] = [t for t in d["texts"] if t["kind"] != "read"]
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(content_copy / "tools" / "build_scenarios.py"), "A1-K2"], check=True, capture_output=True
    )
    scs = json.loads((content_copy / "A1-K2" / "scenarios.json").read_text("utf-8"))["scenarios"]
    assert all([u["kind"] for u in sc["units"]] == ["words", "practice", "role", "role"] for sc in scs)


def test_checker_rejects_more_blanks_than_answer_words(content_copy):
    """Review Aufgabe 10: „No ___ ___ pierdas“ mit der Antwort „lo“ – zwei Lücken, ein Wort."""
    edit_lesson(content_copy, lambda L: L["type"][0].update(s="Hay ___ ___ en la mesa.", a=["un"]))
    out = run_checker(content_copy)
    assert "Lücken" in out and not out.splitlines()[-1].startswith("0 Fehler"), out[-1500:]
