"""Spanische Sätze aus Lektionen, Nachprüfungen und Szenarien: zum Vorrendern und zum Vorlesen nach
einer Antwort. Lückensätze werden mit der Lösung gefüllt; deutsche Anweisungen bleiben draußen."""

import re
from typing import Any

from . import catalog
from .audio import spoken

GAP = re.compile(r"_{3,}")
WORD = re.compile(r"[a-záéíóúüñ]+")


def fill(s: str, answer: str) -> str:
    """Lücken mit der Lösung füllen. Mehrere Lücken und gleich viele Wörter: je Lücke ein Wort."""
    gaps, words = len(GAP.findall(s)), answer.split()
    if gaps > 1 and len(words) == gaps:
        it = iter(words)
        s = GAP.sub(lambda _: next(it), s)
    else:
        s = GAP.sub(answer, s)
    return re.sub(r"\s+", " ", spoken(s))


def solution(item: dict) -> str | None:
    """Lösung eines Aufgaben-Dicts: erste akzeptierte Antwort oder die richtige Auswahl."""
    a, o = item.get("a"), item.get("o")
    if isinstance(a, list) and a and isinstance(a[0], str):
        return a[0]
    if isinstance(a, int) and not isinstance(a, bool) and isinstance(o, list) and 0 <= a < len(o):
        return o[a] if isinstance(o[a], str) else None
    return None


def _lines(text: str) -> list[str]:
    return [x.strip() for x in text.split("\n") if x.strip()]


def _walk(node: Any, out: list[str], key: str = "") -> None:
    if isinstance(node, dict):
        s = node.get("s")
        if isinstance(s, str) and GAP.search(s) and (sol := solution(node)):
            out.append(fill(s, sol))
        if isinstance(node.get("t"), str) and ("ok" in node or "fb" in node):  # Auswahl im Rollenspiel
            out.append(node["t"])
        w = node.get("w")
        if isinstance(w, list) and "de" in node and all(isinstance(x, str) for x in w):  # Satz ordnen
            out.append(" ".join(w))
        if "p" in node and solution(node):  # Wiederholungskarte: spanische Antwort
            out.append(spoken(solution(node) or ""))
        if isinstance(node.get("text"), str) and isinstance(node.get("q"), list):  # Lesetext: Fragen auf Spanisch
            for q in node["q"]:
                if isinstance(q, dict) and isinstance(q.get("q"), str):
                    out.extend([q["q"], *[o for o in q.get("o", []) if isinstance(o, str)]])
        for k, v in node.items():
            if not (k == "o" and node.get("o_de")):  # Auswahl auf Deutsch („Was meint sie?“)
                _walk(v, out, k)
    elif isinstance(node, list):
        for v in node:
            _walk(v, out, key)
    elif isinstance(node, str):
        if key in ("es", "text"):
            out.extend(_lines(node))
        elif key == "model":
            out.append(node.strip())
        elif key == "parrot":
            out.append(node.split("|")[0].strip())


def sentences() -> set[str]:
    out: list[str] = []
    for d in [*catalog.lessons(), *catalog.checks(), *catalog.scenarios()]:
        _walk(d, out)
    return {x for x in out if x and "___" not in x and not x.startswith("-")}  # „-amos“: nur Endungen


def forms() -> set[str]:
    """Einzelne Wörter: zum Antippen in Übungen und Beispielsätzen, dazu die Minimalpaare."""
    texts = [*sentences(), *(w["ex_es"] for w in catalog.words().values())]
    texts += [p[side]["es"] for p in catalog.speech().get("pairs", []) for side in ("a", "b")]
    return {w for s in texts for w in WORD.findall(s.lower())}
