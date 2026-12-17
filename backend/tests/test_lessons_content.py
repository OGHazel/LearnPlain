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

CONTENT = Path(__file__).resolve().parents[2] / "content"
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
    ls = catalog.lessons()
    assert [x["id"] for x in ls] == [f"L{i:02d}" for i in range(1, 8)]
    assert [(x["cluster"], x["block"]) for x in ls] == [
        ("A1-K1", 0),
        ("A1-K1", 0),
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
    assert [x["lesson"] for x in items] == [f"L{i:02d}" for i in range(1, 8) for _ in range(3)]
    assert [x["id"] for x in items[:4]] == ["L01-1", "L01-2", "L01-3", "L02-1"]
    chk = catalog.check("C01")
    assert chk["covers"] == [f"L{i:02d}" for i in range(1, 8)] and chk["choice"] and chk["write"]["req"]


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
