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

from apps.content.services import catalog, spanish

from . import decks, grading, verb_forms
from .numbers_es import digits_to_words

CODES = {
    "GEN": "Genus und Artikel",
    "KON": "Adjektiv-Anpassung",
    "PER": "Verbendung / Person",
    "TEM": "Zeitform",
    "MOD": "Modus",
    "SE": "ser oder estar",
    "PP": "por oder para",
    "PRE": "Präpositionen",
    "PRO": "Pronomen",
    "ORD": "Wortstellung",
    "LEX": "Wortschatz / Fragewörter",
    "REG": "Register",
    "ORT": "Akzente und Schreibung",
}
HIDDEN = {
    "choice": {"a", "ra", "why"},
    "notice": set(),
    "type": {"a", "accent", "rule"},
    "review": {"a", "accent"},
    "write": {"model"},
    "vmc": {"a"},
    "vtype": {"a", "accent", "alt", "es", "id"},
    "vsyn": {"a", "accent"},
    "pair": {"target"},
    "vsay": {"a", "accent", "alt", "es", "ex", "id"},
    "vflip": {"a", "accent", "alt"},
    "form": {"a", "person"},
    # Stapel: auch die id kann die Lösung verraten („aorta“)
    "qa": {"a", "id", "why", "source"},
    "cloze": {"a", "id", "why", "source"},
    "pick": {"a", "id", "why", "source"},
}  # id ist der spanische Wortstamm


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
    if t in ("type", "review", "vtype", "vsyn") and not task.get("test"):  # Prüfung: ohne Hilfen
        exact = task["item"].get("accent") or task["item"]["a"][0]
        it["help"] = {"first": exact.lstrip("¿¡-")[:1], "len": len(exact)}
    if t == "choice" and task.get("st", {}).get("phase") == "r":
        it["phase"] = "r"  # Begründung ist dran (wichtig nach Neuladen)
    if t == "qa" and task.get("st", {}).get("shown"):  # schon aufgedeckt (wichtig nach Neuladen)
        it.update(_revealed(task["item"]))
    if t == "pair":
        it["say"] = task["item"][task["item"]["target"]]["es"]
    if t == "role":
        it["steps"] = [_role_public(x, bool(task.get("test"))) for x in it["steps"]]
        yours = [k for k, x in enumerate(task["item"]["steps"]) if "you" in x]
        done = task.get("st", {}).get("at", 0)
        it["at"] = yours[done] if done < len(yours) else None  # Schritt, der gerade dran ist (nach Neuladen)
    out = {"ch": task["ch"], "type": t, "item": it}
    for k in ("test", "info", "again", "repeat"):
        if task.get(k):
            out[k] = task[k]
    return out


def _role_public(step: dict, test: bool) -> dict:
    if "you" not in step:
        return dict(step)  # Satz des Gegenübers: Spanisch und Deutsch
    out = {"you": step["you"], "q": step["q"]}
    if test:
        out["you"] = "type"  # Generalprobe: immer frei antworten, ohne Auswahl und Tipps
        return out
    if step["you"] == "choice":
        out["o"] = [o["t"] for o in step["o"]]
        if step.get("o_de"):
            out["o_de"] = step["o_de"]
    elif step.get("hint"):
        out["hint"] = step["hint"]
    return out


# ---------- Hilfen ----------


def _idx(ans: dict, key: str, n: int) -> int:
    v = ans.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < n:
        raise BadAnswer(f"„{key}“ muss eine Zahl von 0 bis {n - 1} sein")
    return v


def _text(ans: dict) -> str:
    v = ans.get("text")
    if not isinstance(v, str) or not grading.norm(v) or len(v) > 4000:  # auch „¿?“ ist keine Antwort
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
    res = HANDLERS[task["type"]](task, task["item"], st, ans, is_word)
    if res["done"] or res["ok"]:  # Lösung ist jetzt ohnehin zu sehen: vollständigen Satz vorlesen
        say = _say(task["type"], task["item"])
        if say:
            res["feedback"]["say"] = say
    return res


def written(task: dict, ans: dict, res: dict) -> str:
    """Spanisch, das gerade richtig selbst geschrieben wurde (für das Vokabelheft); sonst leer."""
    t, it = task["type"], task["item"]
    if not res["ok"] or res["feedback"].get("near"):
        return ""
    if t in ("type", "review"):
        return it["a"][0]
    if t == "order" and res["done"]:
        return " ".join(it["w"])
    if t in ("role", "write") and isinstance(ans.get("text"), str):
        return ans["text"]
    return ""


def _say(t: str, it: dict) -> str | None:
    """Spanischer Satz nach der Antwort: Lücken mit Lösung gefüllt. None, wenn die Antwort Deutsch ist."""
    if t in ("choice", "type") and spanish.GAP.search(it.get("s", "")):
        sol = spanish.solution(it)
        return spanish.fill(it["s"], sol) if sol else None
    if t in ("review", "vtype", "vsyn"):
        return spanish.spoken(it["a"][0])
    if t == "order":
        return " ".join(it["w"])
    return None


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
        return _res(
            False,
            False,
            log=[it["code"]] if first else [],
            feedback={"hint": "Die Form stimmt, die Begründung noch nicht."},
        )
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
        return _res(
            False,
            False,
            log=[it["code"]],
            error_card=bool(task.get("ref")),
            feedback={"hint": f"{it['code']} · {CODES.get(it['code'], '')} – schau da noch einmal hin."},
        )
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
        return _res(
            st["passed"], False, feedback={"checks": checks, "model": it["model"], "codes": it.get("codes", [])}
        )
    codes = _strings(ans, "self")
    if not set(codes) <= set(it.get("codes", [])):
        raise BadAnswer("Ungültige Selbstkorrektur")
    return _res(st["passed"], True, [st["passed"]], codes)


def h_review(task, it, st, ans, is_word):
    r = grading.check_text(_text(ans), it["a"], it.get("accent"), is_word)
    srs = [] if task.get("again") else [("rule", it["card"], "rule", (1 if r["accent"] else 2) if r["ok"] else 0)]
    if r["ok"]:
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback=r, srs=srs)
    return _res(
        False, True, [False], [it["code"]], feedback={"exact": r["exact"]}, srs=srs, again=not task.get("again")
    )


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


def _check_word(raw: str, it: dict, is_word) -> dict:
    """Wie check_text; zusätzlich zählt ein anderes Wort mit derselben Bedeutung (other)."""
    r = grading.check_text(raw, it["a"], it.get("accent"), is_word)
    if (not r["ok"] or r["near"]) and it.get("alt"):
        alt = grading.check_text(raw, it["alt"], None, is_word)
        if alt["ok"] and not alt["near"]:
            return {**r, "ok": True, "accent": False, "near": False, "other": True}
    return r


def h_vtype(task, it, st, ans, is_word):
    r = _check_word(_text(ans), it, is_word)
    grade = (1 if r["accent"] or r.get("other") else 2) if r["ok"] else 0
    srs = [("word", it["id"], "produce", grade)]
    if r["ok"]:
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback=r, srs=srs)
    return _res(
        False, True, [False], [_vocab_code(it, _text(ans), r["exact"])], feedback={"exact": r["exact"]}, srs=srs
    )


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


ROLE_TRIES = 2


def role_norm(text: str) -> str:
    """Klein, ohne Akzente, ohne Satzzeichen, einfache Leerzeichen (wie die Erkennungsmuster)."""
    t = grading.strip_accents(text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t)).strip()


def _role_hit(step: dict, text: str) -> bool:
    n = role_norm(text)
    if step["you"] == "type":
        spelled = role_norm(digits_to_words(text))  # „2 veces“ wie „dos veces“
        return any(all(re.search(p, t) for p in step["acc"]) for t in (n, spelled))
    right = role_norm(next(o["t"] for o in step["o"] if o.get("ok")))
    return bool(re.search(rf"(?<!\w){re.escape(right)}(?!\w)", n))


def _role_model(step: dict) -> str:
    return step.get("model") or next(o["t"] for o in step["o"] if o.get("ok"))


def h_role(task, it, st, ans, is_word):
    """Rollenspiel Schritt für Schritt. Antwort: {"step": k, "text": "…"} oder {"step": k, "o": i}."""
    steps = it["steps"]
    yours = [k for k, x in enumerate(steps) if "you" in x]
    st.setdefault("at", 0)
    k = ans.get("step")
    if st["at"] >= len(yours) or k != yours[st["at"]]:
        raise BadAnswer("Dieser Schritt ist gerade nicht dran")
    step, test = steps[k], bool(task.get("test"))
    first_try = st["tries"] == 0
    log: list[str] = []
    if step["you"] == "choice" and not test:
        o = step["o"][_idx(ans, "o", len(step["o"]))]
        if not o.get("ok"):  # falsche Option: Rückmeldung, nochmal wählen
            st["tries"] += 1
            return _res(
                False,
                False,
                log=[o.get("code") or "LEX"] if first_try else [],
                feedback={"fb": o.get("fb", ""), "step_done": False},
            )
        hit = True
    else:
        hit = _role_hit(step, _text(ans))
        if not hit and not test and st["tries"] + 1 < ROLE_TRIES:  # Rollenspiel: zweiter Versuch mit Tipp
            st["tries"] += 1
            return _res(False, False, log=["LEX"], feedback={"hint": step.get("hint", ""), "step_done": False})
        if not hit and (test or first_try):
            log = ["LEX"]
    fb = {"model": _role_model(step)}
    st["at"] += 1
    st["tries"] = 0
    done = st["at"] >= len(yours)
    return _res(
        hit,
        done,
        [hit and first_try],
        log,
        feedback={**fb, "step_done": True, "next_step": None if done else yours[st["at"]]},
    )


# ---------- Sprechen ----------
# Prüfergebnisse des Aussprache-Dienstes kommen nur über sessions.answer_speech (Schlüssel mit „_“);
# ohne Dienst schickt der Client ein Transkript der Browser-Spracherkennung.

PARROT_PASS = 70  # Punkte von 100
PARROT_TRIES = 3
TRANSCRIPT_PASS = 0.8  # Anteil der Wörter, die im Transkript vorkommen müssen
SAY_TRIES = 2


def _transcript(ans: dict) -> str | None:
    v = ans.get("transcript")
    if v is None:
        return None
    if not isinstance(v, str) or len(v) > 500:
        raise BadAnswer("Transkript fehlt oder ist zu lang")
    return v


def _words_hit(target: str, heard: str) -> float:
    want = role_norm(target).split()
    got = {*role_norm(heard).split(), *role_norm(digits_to_words(heard)).split()}  # Erkennung schreibt gern Ziffern
    return sum(w in got for w in want) / max(1, len(want))


def h_parrot(task, it, st, ans, is_word):
    a, t = ans.get("_assess"), _transcript(ans)
    if a is not None:
        ok = a.get("score", 0) >= PARROT_PASS
        issues = {x.get("id") for x in a.get("issues", [])}
        sounds = {sid: sid not in issues for sid in a.get("checked", [])}
        fb = {
            "score": a.get("score", 0),
            "words": a.get("words", []),
            "issues": a.get("issues", []),
            "notes": a.get("notes", []),
        }
    elif t is not None:
        ok, sounds, fb = _words_hit(it["es"], t) >= TRANSCRIPT_PASS, {}, {"heard": t}
    else:
        raise BadAnswer("Aufnahme oder Transkript fehlt")
    first = st["tries"] == 0
    st["tries"] += 1
    done = ok or st["tries"] >= PARROT_TRIES
    return _res(ok, done, [ok and first] if done else [], feedback={**fb, "exact": it["es"]}, sounds=sounds)


def h_pair(task, it, st, ans, is_word):
    p, t = ans.get("_pair"), _transcript(ans)
    if p is not None:
        pick = p.get("pick")
        heard = it[pick]["es"] if pick in ("a", "b") else None
    elif t is not None:
        n = role_norm(t).split()
        heard = next((it[k]["es"] for k in ("a", "b") if role_norm(it[k]["es"]) in n), None)
    else:
        raise BadAnswer("Aufnahme oder Transkript fehlt")
    ok = heard == it[it["target"]]["es"]
    first = st["tries"] == 0
    st["tries"] += 1
    done = ok or st["tries"] >= SAY_TRIES
    return _res(
        ok,
        done,
        [ok and first] if done else [],
        feedback={"heard": heard, "unsure": heard is None},
        sounds={it["s"]: ok},
    )


def h_vsay(task, it, st, ans, is_word):
    s_ = ans.get("_stt")
    text = s_.get("text", "") if s_ is not None else _transcript(ans)
    if text is None:
        raise BadAnswer("Aufnahme oder Transkript fehlt")
    r = _check_word(text, it, is_word)
    first = st["tries"] == 0
    st["tries"] += 1
    ok = bool(r["ok"])
    done = ok or st["tries"] >= SAY_TRIES
    grade = 2 if ok and first and not r.get("other") else 1 if ok else 0
    return _res(
        ok,
        done,
        [ok and first] if done else [],
        feedback={"heard": text, "exact": it["es"]},
        srs=[("word", it["id"], "produce", grade)] if done else [],
    )


def h_dict(task, it, st, ans, is_word):
    """Diktat (ohne Mikrofon statt Papagei): hören und tippen, bewertet wie Eintippen mit einem Versuch."""
    r = grading.check_text(_text(ans), [it["es"]], None, is_word)
    return _res(r["ok"], True, [r["ok"]], feedback={"exact": it["es"], "accent": r.get("accent")})


def h_form(task, it, st, ans, is_word):
    """Verbform eintippen (Formen-Trainer). Der Lernstand gehört zu Verb und Zeit."""
    wid, _, tense = it["id"].rpartition(":")
    r = verb_forms.check(wid, tense, it["person"], _text(ans), it["a"][0])
    again = bool(task.get("again"))
    srs = [] if again else [("form", it["id"], "produce", (1 if r["accent"] else 2) if r["ok"] else 0)]
    if r["ok"]:
        feedback = {k: r[k] for k in ("ok", "accent", "near", "exact")}
        return _res(True, True, [True], ["ORT"] if r["accent"] else [], feedback=feedback, srs=srs)
    feedback = {"exact": r["exact"], "hint": r["hint"]}
    return _res(False, True, [False], [r["code"]], feedback=feedback, srs=srs, again=not again)


def _revealed(it) -> dict:
    return {"exact": it["a"][0], "why": it["why"], "note": f"Quelle: {it['source']}"}


def _card_res(task, it, ok: bool, grade: int, **feedback) -> dict:
    """Ergebnis einer Stapelkarte: mit Erklärung und Quelle; Falsches kommt in derselben Runde noch einmal."""
    again = bool(task.get("again"))
    feedback = {**_revealed(it), "plain": True, **feedback}  # plain: Erklärung zum Lesen, nicht gleich weiter
    srs = [] if again else [("card", it["id"], "recognize", grade)]
    return _res(ok, True, [ok], feedback=feedback, srs=srs, again=not ok and not again)


def h_qa(task, it, st, ans, is_word):
    """Frage und Antwort: erst aufdecken, dann selbst einschätzen."""
    if not st.get("shown"):
        if ans.get("show") is not True:
            raise BadAnswer("Bitte erst die Antwort aufdecken")
        st["shown"] = True
        return _res(None, False, feedback=_revealed(it))
    knew = ans.get("knew")
    if not isinstance(knew, bool):
        raise BadAnswer("„knew“ muss true oder false sein")
    return _card_res(task, it, knew, 2 if knew else 0)


def h_cloze(task, it, st, ans, is_word):
    r = decks.check_cloze(_text(ans), it["a"])
    if r["near"] and not st.get("near"):
        # Tippfehler oder Gegenteil („Hypotonie“ statt „Hypertonie“)? Das weiß nur, wer getippt hat.
        st["near"] = True
        return _res(False, False, feedback={"hint": "Knapp daneben. Schau dir die Schreibung noch einmal genau an."})
    return _card_res(task, it, r["ok"], (1 if st.get("near") else 2) if r["ok"] else 0)


def h_pick(task, it, st, ans, is_word):
    ok = _idx(ans, "o", len(it["o"])) == it["a"]
    solution = {**it, "a": [it["o"][it["a"]]]}
    return _card_res(task, solution, ok, 2 if ok else 0)


HANDLERS = {
    "form": h_form,
    "qa": h_qa,
    "cloze": h_cloze,
    "pick": h_pick,
    "parrot": h_parrot,
    "pair": h_pair,
    "vsay": h_vsay,
    "dict": h_dict,
    "role": h_role,
    "theory": h_ack,
    "vintro": h_ack,
    "notice": h_notice,
    "choice": h_choice,
    "type": h_type,
    "order": h_order,
    "read": h_read,
    "write": h_write,
    "review": h_review,
    "vmc": h_vmc,
    "vflip": h_vflip,
    "vtype": h_vtype,
    "vsyn": h_vsyn,
}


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
            return {
                "p": p,
                "a": x["a"],
                "accent": x.get("accent"),
                "code": x["code"],
                "card": card,
                "src": "deinen Fehlern",
            }
        x = lesson["srs"][int(parts[1])]
    except (KeyError, IndexError, ValueError):
        return None
    if x.get("vars"):
        return {"vars": x["vars"], "code": x["code"], "card": card, "src": lesson["id"]}
    return {"p": x["p"], "a": x["a"], "accent": x.get("accent"), "code": x["code"], "card": card, "src": lesson["id"]}
