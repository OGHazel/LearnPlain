"""Bewertung von Antworten (Vorbild: checkAnswer und reqChecks im Prototyp).

Getippte Antworten: Groß-/Kleinschreibung, Satzzeichen am Rand und fehlende Akzente sind
kein Fehler (Akzente geben aber einen Hinweis). Kleine Tippfehler werden toleriert, solange
die Eingabe keine andere echte Wortform ist (z. B. „hablo“ statt „habla“).
"""

import re
import unicodedata


def norm(s: str) -> str:
    s = re.sub(r"\s+", " ", s.strip().lower())
    return re.sub(r"^[¿¡]+", "", re.sub(r"[.!?¿¡,]+$", "", s)).strip()


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def check_text(raw: str, accepted: list[str], accent: str | None = None, is_word=lambda w: False) -> dict:
    """ok, accent (Akzent/Tippfehler-Hinweis), near (Tippfehler), exact. Leere Eingabe ist einfach falsch."""
    v = norm(raw or "")
    exact = accent or accepted[0]
    if not v:
        return {"ok": False, "accent": False, "near": False, "exact": exact}
    ok = [norm(a) for a in accepted]
    if v in ok:
        return {"ok": True, "accent": bool(accent) and v != norm(exact), "near": False, "exact": exact}
    if any(strip_accents(o) == strip_accents(v) for o in ok):
        return {"ok": True, "accent": True, "near": False, "exact": exact}
    for o in ok:
        allowed = 2 if len(o) > 8 else 1
        if len(o) > 2 and levenshtein(strip_accents(v), strip_accents(o)) <= allowed and not is_word(v):
            return {"ok": True, "accent": True, "near": True, "exact": exact}
    return {"ok": False, "accent": False, "near": False, "exact": exact}


def sentence_count(text: str) -> int:
    return len([x for x in re.split(r"[.!?]+", text) if len(x.strip()) > 2])


def writing_checks(w: dict, text: str) -> list[dict]:
    """Pflichtpunkte einer Schreibaufgabe: Mindestzahl an Sätzen und Muster (min, neg)."""
    n = sentence_count(text)
    out = [{"ok": n >= w["minSent"], "label": f"{w['minSent']}+ Sätze (bisher: {n})"}]
    for q in w.get("req", []):
        hits = len(re.findall(q["re"], text, re.I))
        out.append({"ok": hits == 0 if q.get("neg") else hits >= q.get("min", 1), "label": q["label"]})
    return out
