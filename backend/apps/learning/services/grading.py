"""Bewertung von Antworten (Vorbild: checkAnswer und reqChecks im Prototyp).

Getippte Antworten: Groß-/Kleinschreibung, Satzzeichen am Rand und fehlende Akzente sind
kein Fehler (Akzente geben aber einen Hinweis). Gleichwertiges zählt voll: Ziffern statt Zahlwort im Satz,
ein passendes Subjektpronomen davor, -se statt -ra im Subjuntivo. Kleine Tippfehler werden toleriert, solange
dabei keine andere echte Wortform herauskommt (z. B. „hablo“ statt „habla“).
"""

import re
import unicodedata

from .numbers_es import words_to_digits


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


VOWEL = "aeiouáéíóú"
SE_FORM = re.compile(rf"\b(\w*[{VOWEL}]\w*[aá]|\w+[eé])se(s|n|mos|is)?\b")  # hablase, comiésemos; nicht: clase, ese


def _plain(s: str) -> str:
    """Ohne Satzzeichen im Inneren; Uhrzeiten (7:30) und Kommazahlen bleiben."""
    s = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", norm(s))
    return re.sub(r"\s+", " ", re.sub(r"(?<!\d)[,;:]|[,;:](?!\d)|[.!?¿¡«»\"“”]", " ", s)).strip()


def _canon(s: str) -> str:
    """Gleichwertige Schreibweisen auf eine bringen."""
    return words_to_digits(SE_FORM.sub(r"\1ra\2", _plain(s)))


HE = {"él", "ella", "usted"}
THEY = {"ellos", "ellas", "ustedes"}
WE = {"nosotros", "nosotras"}
YOU = {"vosotros", "vosotras"}
SUBJECTS = {"yo", "tú", "tu", *HE, *THEY, *WE, *YOU}
BEFORE_VERB = {"no", "ya", "me", "te", "se", "lo", "la", "le", "nos", "os", "los", "las", "les"}
# Endung -> Subjekte, die dazu passen; die erste passende Zeile gilt
AGREES: list[tuple[str, set[str]]] = [
    (r"^es$", HE),
    (r"mos$", WE),
    (r"(áis|éis|ais|eis|ís|^sois)$", YOU),
    (r"n$", THEY),
    (r"(s|ste)$", {"tú", "tu"}),
    (r"(uvo|izo|ijo|ino|iso|udo|uso|upo|ujo)$", {"yo", *HE}),  # tuvo, hizo, dijo; aber auch: yo uso
    (r"(o|oy|é|í|i|^he)$", {"yo"}),
    (r"(ó|á)$", HE),
    (r"(ía|ba|ra|e)$", {"yo", *HE}),
    (r"a$", HE),
]


def _drop_subject(v: str, target: str) -> str:
    """„yo no trabajo“ -> „no trabajo“, wenn das Pronomen in der Lösung fehlt und zum Verb passt."""
    first, _, rest = v.partition(" ")
    if first not in SUBJECTS or not rest or target.split(" ")[0] in SUBJECTS:
        return v
    verb = next((t for t in target.split() if t not in BEFORE_VERB), "")
    fits = next((who for end, who in AGREES if re.search(end, verb)), set())
    return rest if first in fits else v


def _is_typo(v: str, o: str, is_word) -> bool:
    """Höchstens zwei Buchstaben daneben (kurze Antworten: einer), und zwar innerhalb eines Wortes, aus dem dabei
    kein anderes echtes Wort wird. „es“ statt „sea“ oder eine fehlende Präposition ist kein Tippfehler."""
    typed = v.split()  # is_word sieht das Wort, wie es getippt wurde: „comió“ ist echt, „comio“ nicht
    v, o = strip_accents(v), strip_accents(o)
    if len(o) <= 2 or levenshtein(v, o) > (2 if len(o) > 8 else 1):
        return False
    a, b = v.split(), o.split()
    if len(a) != len(b):
        return "".join(a) == "".join(b)  # nur ein Leerzeichen zu viel oder zu wenig
    for x, y, raw in zip(a, b, typed, strict=True):
        if x == y:
            continue
        swapped = sorted(x) == sorted(y)  # Buchstabendreher
        if re.search(r"\d", x + y) or len(y) <= 2 or is_word(raw):
            return False
        if levenshtein(x, y) > (2 if len(y) > 8 or swapped else 1):
            return False
    return True


def check_text(raw: str, accepted: list[str], accent: str | None = None, is_word=lambda w: False) -> dict:
    """ok, accent (Akzent/Tippfehler-Hinweis), near (Tippfehler), exact. Leere Eingabe ist einfach falsch."""
    v = norm(raw or "")
    exact = accent or accepted[0]
    if not v:
        return {"ok": False, "accent": False, "near": False, "exact": exact}
    ok = [norm(a) for a in accepted]
    if v in ok:
        return {"ok": True, "accent": bool(accent) and v != norm(exact), "near": False, "exact": exact}
    plain = [(_drop_subject(_plain(v), _plain(o)), _plain(o)) for o in ok]
    pairs = [(_canon(a), _canon(b)) for a, b in plain]
    if any(a == b for a, b in pairs):
        return {"ok": True, "accent": False, "near": False, "exact": exact}
    if any(strip_accents(a) == strip_accents(b) for a, b in pairs):
        return {"ok": True, "accent": True, "near": False, "exact": exact}
    if any(_is_typo(a, b, is_word) for a, b in plain):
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
