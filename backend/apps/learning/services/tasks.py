"""Aufgabentypen einer Sitzung: was der Client sehen darf und wie eine Antwort bewertet wird.

Jede Aufgabe ist ein Dict {ch, type, item, test?, info?, again?, ref?, st?}; `item` enthält die
Lösung und bleibt auf dem Server, `st` ist der Bearbeitungsstand (Versuche, Phase).

`handle` gibt ein Ergebnis zurück, das sessions.py anwendet:
  ok        richtig / falsch / None (nicht bewertet)
  done      Aufgabe abgeschlossen -> weiter zur nächsten
  feedback  Hinweise für die Anzeige (exact, why, hint, rule, …)
  count     Liste von Wertungen für die Trefferquote (True/False)
  log       Fehlercodes für die Baustellen
  srs       [(item_kind, item_id, skill, note)] für die Wiederholung
  again     Aufgabe am Kapitelende wiederholen
  error_card  Regelkarte aus einem Tippfehler anlegen (ref der Aufgabe)
"""
import random
import re

from apps.content.services import catalog

from . import grading

CODES = {"GEN": "Genus und Artikel", "KON": "Adjektiv-Anpassung", "PER": "Verbendung / Person", "TEM": "Zeitform",
         "MOD": "Modus", "SE": "ser oder estar", "PP": "por oder para", "PRE": "Präpositionen", "PRO": "Pronomen",
         "ORD": "Wortstellung", "LEX": "Wortschatz / Fragewörter", "REG": "Register", "ORT": "Akzente und Schreibung"}
HIDDEN = {"choice": {"a", "ra", "why"}, "notice": set(), "type": {"a", "accent", "rule"}, "review": {"a", "accent"},
          "write": {"model"}, "vmc": {"a"}, "vtype": {"a", "accent"}, "vsyn": {"a", "accent"}}


class BadAnswer(ValueError):
    pass


# ---------- Ansicht für den Client ----------

PUNCT = re.compile(r"^[¿¡\"“(]+|[.,;:!?\"”)…]+$")


def tiles_of(words: list[str]) -> list[str]:
    """Kacheln ohne Satzzeichen, erstes Wort klein (außer Namen): ¿…? und Großschreibung
    sollen die Lösung nicht verraten."""
    toks = [PUNCT.sub("", w) for w in words]
    toks = [t for t in toks if t]
    if toks and catalog.is_word_form(toks[0].lower()):
        toks[0] = toks[0][0].lower() + toks[0][1:]
    return toks


def public(task: dict) -> dict:
    t, it = task["type"], dict(task["item"])
    for k in HIDDEN.get(t, ()):
        it.pop(k, None)
    if t == "notice":
        it["q"] = {k: v for k, v in it["q"].items() if k not in ("a", "why")}
    if t == "read":
        it["q"] = [{"q": q["q"], "o": q["o"]} for q in it["q"]]
    if t == "order":
        tiles = tiles_of(it.pop("w"))
        random.Random(" ".join(tiles)).shuffle(tiles)
        it["tiles"] = tiles
    if t in ("type", "review", "vtype", "vsyn") and not task.get("test"):   # Prüfung: ohne Hilfen
        exact = task["item"].get("accent") or task["item"]["a"][0]
        it["help"] = {"first": exact.lstrip("¿¡-")[:1], "len": len(exact)}
    out = {"ch": task["ch"], "type": t, "item": it}
    for k in ("test", "info", "again", "repeat"):
        if task.get(k):
            out[k] = task[k]
    return out


# ---------- Hilfen ----------

def _idx(ans: dict, key: str, n: int) -> int:
    v = ans.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < n:
        raise BadAnswer(f"„{key}“ muss eine Zahl von 0 bis {n - 1} sein")
    return v


def _text(ans: dict) -> str:
    v = ans.get("text")
    if not isinstance(v, str) or not v.strip() or len(v) > 4000:
        raise BadAnswer("Bitte eine Antwort eingeben")
    return v


def _strings(ans: dict, key: str) -> list[str]:
    v = ans.get(key)
    if not isinstance(v, list) or len(v) > 100 or not all(isinstance(x, str) for x in v):
        raise BadAnswer(f"„{key}“ muss eine Liste von Texten sein")
    return v


def _res(ok, done, count=None, log=(), feedback=None, **kw):
    return {"ok": ok, "done": done, "count": list(count or []), "log": list(log), "feedback": feedback or {}, **kw}


# ---------- Bewertung je Typ ----------

def handle(task: dict, ans: dict, is_word=lambda w: False) -> dict:
    st = task.setdefault("st", {"tries": 0, "first": True})
    return HANDLERS[task["type"]](task, task["item"], st, ans, is_word)


def h_ack(task, it, st, ans, is_word):
    return _res(None, True)


def h_notice(task, it, st, ans, is_word):
    q = it["q"]
    if _idx(ans, "o", len(q["o"])) == q["a"]:
        return _res(True, True, [st["first"]], feedback={"why": q.get("why", "")})
    st["first"] = False
    return _res(False, False, feedback={"hint": "Schau dir die markierten Wörter noch einmal an."})


def h_choice(task, it, st, ans, is_word):
    first = st["first"]
    if st.get("phase") == "r":
        if _idx(ans, "r", len(it["r"])) == it["ra"]:
            return _res(True, True, [first], feedback={"why": it["r"][it["ra"]]})
        st["first"] = False
        return _res(False, False, log=[it["code"]] if first else [],
                    feedback={"hint": "Die Form stimmt, die Begründung noch nicht."})
    k = _idx(ans, "o", len(it["o"]))
    if k == it["a"]:
        if it.get("r"):
            st["phase"] = "r"
            return _res(True, False, feedback={"why": "Richtig. Und warum?", "ask_reason": True})
        return _res(True, True, [first], feedback={"why": it.get("why", "Richtig.")})
    st["first"] = False
    log = [it["code"]] if first else []
    if task.get("test"):
        return _res(False, True, [False], log, feedback={"exact": it["o"][it["a"]], "why": it.get("why", "")})
    return _res(False, False, log=log, feedback={"hint": "Noch nicht. Was drückt der Satz aus?"})


def h_type(task, it, st, ans, is_word):
    r = grading.check_text(_text(ans), it["a"], it.get("accent"), is_word)
    test = task.get("test")
    if r["ok"]:
        ok_count = st["tries"] == 0 or (not test and st["tries"] == 1)
        return _res(True, True, [ok_count], ["ORT"] if r["accent"] else [], feedback=r)
    if test:
        return _res(False, True, [False], [it["code"]], feedback={"exact": r["exact"]})
    st["tries"] += 1
    if st["tries"] == 1:
        return _res(False, False, log=[it["code"]], error_card=bool(task.get("ref")),
                    feedback={"hint": f"{it['code']} · {CODES.get(it['code'], '')} – schau da noch einmal hin."})
    if st["tries"] == 2:
        return _res(False, False, feedback={"rule": it.get("rule", "")})
    return _res(False, True, [False], feedback={"exact": r["exact"], "rule": it.get("rule", "")})


def h_order(task, it, st, ans, is_word):
    target = " ".join(it["w"])
    if st.get("phase") != "text":
        tiles = _strings(ans, "tiles")
        want = tiles_of(it["w"])
        if sorted(tiles) != sorted(want):
            raise BadAnswer("Bitte alle Kacheln verwenden")
        if tiles == want:
            st["phase"] = "text"
            return _res(True, False, feedback={"why": it.get("tip", ""), "next": "Jetzt aus dem Gedächtnis tippen."})
        log = [it["code"]] if st["first"] else []
        st["first"] = False
        return _res(False, False, log=log, feedback={"hint": it.get("tip", "")})
    r = grading.check_text(_text(ans), [target], None, is_word)
    if r["ok"]:
        return _res(True, True, [st["first"]], ["ORT"] if r["accent"] else [], feedback=r)
    log = [it["code"]] if st["first"] else []
    st["first"] = False
    return _res(False, False, log=log, feedback={"exact": target, "hint": "Tippe den Satz noch einmal."})


def h_read(task, it, st, ans, is_word):
    qi = st.get("q", 0)
    if ans.get("q") != qi:
        raise BadAnswer(f"Als Nächstes ist Frage {qi} dran")
    q = it["q"][qi]
    ok = _idx(ans, "o", len(q["o"])) == q["a"]
    st["q"] = qi + 1
    return _res(ok, st["q"] >= len(it["q"]), [ok], [] if ok else ["LEX"], feedback={"answer": q["a"]})


def h_write(task, it, st, ans, is_word):
    if st.get("phase") != "self":
        text = _text(ans)
        if len(text.strip()) < 5:
            raise BadAnswer("Bitte etwas mehr schreiben")
        checks = grading.writing_checks(it, text)
        st.update(phase="self", passed=all(c["ok"] for c in checks), text=text)
        return _res(st["passed"], False, feedback={"checks": checks, "model": it["model"], "codes": it.get("codes", [])})
    codes = _strings(ans, "self")
    if not set(codes) <= set(it.get("codes", [])):
        raise BadAnswer("Ungültige Selbstkorrektur")
    return _res(st["passed"], True, [st["passed"]], codes)


def h_review(task, it, st, ans, is_word):
    r = grading.check_text(_text(ans), it["a"], it.get("accent"), is_word)
    srs = [] if task.get("again") else [("rule", it["card"], "rule", (1 if r["accent"] else 2) if r["ok"] else 0)]
    if r["ok"]:
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback=r, srs=srs)
    return _res(False, True, [False], [it["code"]], feedback={"exact": r["exact"]}, srs=srs,
                again=not task.get("again"))


def h_vmc(task, it, st, ans, is_word):
    if _idx(ans, "o", len(it["o"])) == it["a"]:
        return _res(True, True, [st["first"]], feedback={"exact": it["o"][it["a"]]})
    log = ["LEX"] if st["first"] else []
    st["first"] = False
    return _res(False, False, log=log, feedback={"hint": "Noch nicht."})


def h_vflip(task, it, st, ans, is_word):
    knew = ans.get("knew")
    if not isinstance(knew, bool):
        raise BadAnswer("„knew“ muss true oder false sein")
    return _res(knew, True, [knew], srs=[("word", it["id"], "recognize", 2 if knew else 0)])


def h_vtype(task, it, st, ans, is_word):
    r = grading.check_text(_text(ans), it["a"], it.get("accent"), is_word)
    grade = (1 if r["accent"] else 2) if r["ok"] else 0
    srs = [("word", it["id"], "produce", grade)]
    if r["ok"]:
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback=r, srs=srs)
    return _res(False, True, [False], [_vocab_code(it, _text(ans), r["exact"])], feedback={"exact": r["exact"]}, srs=srs)


def _vocab_code(it, raw, exact) -> str:
    """Nur der Artikel falsch („el mesa“) -> GEN, sonst LEX."""
    a, e = grading.norm(raw).split(" ", 1), grading.norm(exact).split(" ", 1)
    same_noun = len(a) == 2 == len(e) and grading.strip_accents(a[1]) == grading.strip_accents(e[1])
    return "GEN" if it.get("wt") == "N" and same_noun else "LEX"


def h_vsyn(task, it, st, ans, is_word):
    r = grading.check_text(_text(ans), it["a"], it.get("accent"), is_word)
    if r["ok"]:
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback={**r, "note": it.get("note", "")})
    return _res(False, True, [False], ["LEX"], feedback={"exact": r["exact"], "note": it.get("note", "")})


HANDLERS = {"theory": h_ack, "vintro": h_ack, "notice": h_notice, "choice": h_choice, "type": h_type,
            "order": h_order, "read": h_read, "write": h_write, "review": h_review, "vmc": h_vmc,
            "vflip": h_vflip, "vtype": h_vtype, "vsyn": h_vsyn}


# ---------- Inhalte für Aufgaben ----------

def word_item(wid: str) -> dict | None:
    w = catalog.words().get(wid)
    if not w:
        return None
    return {"id": wid, "es": w["es"], "de": w["de"], "wt": w["wt"], "emoji": w["emoji"], "ex": [w["ex_es"], w["ex_de"]]}


def card_item(card: str) -> dict | None:
    """Regelkarte aus der Wiederholung: "L01:3" (srs-Eintrag) oder "L01:type:2" (aus einem Fehler)."""
    parts = card.split(":")
    lesson = catalog.lesson(parts[0]) or catalog.check(parts[0])
    if not lesson:
        return None
    try:
        if len(parts) == 3:
            x = lesson[parts[1]][int(parts[2])]
            p = x["s"] + (f" ({x['h']})" if x.get("h") else "")
            return {"p": p, "a": x["a"], "accent": x.get("accent"), "code": x["code"], "card": card, "src": "deinen Fehlern"}
        x = lesson["srs"][int(parts[1])]
    except (KeyError, IndexError, ValueError):
        return None
    if x.get("vars"):
        return {"vars": x["vars"], "code": x["code"], "card": card, "src": lesson["id"]}
    return {"p": x["p"], "a": x["a"], "accent": x.get("accent"), "code": x["code"], "card": card, "src": lesson["id"]}
