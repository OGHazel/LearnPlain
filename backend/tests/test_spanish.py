"""Aufgabe 13: alle spanischen Sätze und Wortformen vorlesbar (vorgerendert), Lücken mit Lösung."""

from apps.content.services import audio_renderer, spanish


def test_fill_gaps_with_solution():
    assert spanish.fill("(yo) ___ en Valencia.", "vivo") == "vivo en Valencia."
    assert spanish.fill("Me ___ Jonas.", "llamo") == "Me llamo Jonas."
    assert spanish.fill("No ___ ___ digas.", "se lo") == "No se lo digas."  # je Lücke ein Wort
    assert spanish.fill("___ ___ problema", "el") == "el el problema"  # unpassend: alle Lücken gleich
    assert spanish.fill("Hola.", "x") == "Hola."


def test_sentences_cover_lessons_scenarios_and_texts(db):
    s = spanish.sentences()
    assert "Me llamo Jonas." in s  # Lückensatz im Szenario, mit Lösung
    assert "¡Hola! Me llamo Lucía. ¿Y tú?" in s  # Rollenspiel, Gegenüber
    assert "Soy de Alemania." in s  # Antwortmöglichkeit im Rollenspiel
    assert "Nombre: Lucía" in s  # Lesetext, Zeile für Zeile
    assert "La ciudad es grande." in s  # Nachsprechen, nur der spanische Teil
    assert not [x for x in s if "___" in x or "|" in x or x.startswith("-")]  # keine Endungen wie „-amos“
    assert "Sag deinen Namen." not in s  # deutsche Arbeitsanweisungen bleiben draußen
    assert "Der Zug fällt aus." not in s  # Auswahl auf Deutsch im Rollenspiel (o_de)
    assert "¿Cuántos años tiene Lucía?" in s  # Fragen zum Lesetext sind Spanisch
    assert "el oder la?" not in s  # Fragen in Lektionen sind Deutsch


def test_forms_are_single_lowercase_words(db):
    f = spanish.forms()
    assert {"llamo", "ciudad", "lucía"} <= f
    assert all(x.isalpha() and x == x.lower() for x in f)


def test_renderer_knows_sentences_and_forms(db):
    kinds = {k for k, _, _ in audio_renderer.targets({"sentence", "form"})}
    assert kinds == {"sentence", "form"}
    assert set(audio_renderer.KINDS) >= {"word", "example", "puzzle", "sentence", "form"}


# ---------- Wort antippen: nachschlagen ----------


def _lookup(client, form):
    return client.get("/api/content/lookup", {"form": form})


def test_lookup_conjugated_form(client):
    d = _lookup(client, "Tengo").json()  # groß geschrieben am Satzanfang
    assert d["form"] == "tengo"
    assert {"es": "tener", "de": ["haben"]} in d["entries"]


def test_lookup_only_exact_forms(client):
    es = [e["es"] for e in _lookup(client, "dar").json()["entries"]]
    assert es == ["dar"]  # keine Wendungen, die nur mit „dar“ anfangen


def test_lookup_function_word(client):
    assert _lookup(client, "porque").json()["entries"] == [{"es": "porque", "de": ["weil"]}]
    assert _lookup(client, "no").json()["entries"][0]["de"] == ["nein", "nicht"]


def test_lookup_verb_with_attached_pronoun(client):
    assert any(e["es"] == "dar" for e in _lookup(client, "darme").json()["entries"])


def test_lookup_unknown_and_bad_input(client):
    assert _lookup(client, "xyzq").json()["entries"] == []
    assert _lookup(client, "x" * 41).status_code == 422
    assert _lookup(client, "").status_code == 422
    from django.test import Client

    assert Client().get("/api/content/lookup", {"form": "tengo"}).status_code == 401


def test_every_function_word_has_a_translation():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "packages" / "spanisch"
    func = {w for ws in json.loads((root / "func_words.json").read_text(encoding="utf-8")).values() for w in ws}
    gloss = json.loads((root / "glossary.json").read_text(encoding="utf-8"))["func"]
    assert sorted(func - set(gloss)) == []


# ---------- Nach der Antwort: vollständiger spanischer Satz zum Vorlesen ----------

from apps.learning.services import tasks  # noqa: E402


def _task(type_, item, **kw):
    return {"ch": "practice", "type": type_, "item": item, **kw}


def test_say_after_choice_fills_the_gap():
    t = _task("choice", {"s": "Me ___ Jonas.", "o": ["llamo", "tengo"], "a": 0, "code": "LEX"})
    assert tasks.handle(t, {"o": 0})["feedback"]["say"] == "Me llamo Jonas."


def test_say_only_when_solved_or_shown():
    t = _task("type", {"s": "(yo) ___ en Valencia.", "a": ["vivo"], "code": "PER"})
    assert "say" not in tasks.handle(t, {"text": "tengo"})["feedback"]  # erster Fehlversuch: Lösung bleibt geheim
    tasks.handle(t, {"text": "tengo"})
    assert tasks.handle(t, {"text": "tengo"})["feedback"]["say"] == "vivo en Valencia."  # aufgelöst


def test_say_for_vocab_and_review():
    vt = _task("vtype", {"id": "mesa", "es": "la mesa", "de": ["Tisch"], "a": ["la mesa"], "wt": "N"})
    assert tasks.handle(vt, {"text": "la mesa"})["feedback"]["say"] == "la mesa"
    rv = _task("review", {"p": "Tisch → ?", "a": ["la mesa"], "code": "GEN", "card": "L01:0"})
    assert tasks.handle(rv, {"text": "la mesa"})["feedback"]["say"] == "la mesa"


def test_no_say_for_german_answers():
    t = _task("vmc", {"es": "la mesa", "o": ["Tisch", "Stuhl"], "a": 0})
    assert "say" not in tasks.handle(t, {"o": 0})["feedback"]  # Antwort ist Deutsch, das Wort lief schon vorher


def test_every_rendered_sentence_can_be_found(client):
    # Changes after CR 13: lange Lesetext-Zeilen (bis über 2.500 Zeichen) wurden gerendert, die Suche lehnte sie ab
    from apps.content.controllers.words import AUDIO_TEXT_MAX

    s = spanish.sentences()
    assert max(map(len, s)) <= AUDIO_TEXT_MAX
    longest = max(s, key=len)
    assert client.get("/api/content/audio", {"text": longest}).status_code == 200
    assert client.get("/api/content/audio", {"text": "x" * (AUDIO_TEXT_MAX + 1)}).status_code == 422


def test_everything_the_app_speaks_has_a_clip(db):
    # Changes after CR 15: „Satz ordnen“, Minimalpaare und Wörter aus Beispielsätzen fielen auf die Browserstimme zurück
    from apps.content.models import Word
    from apps.content.services import catalog

    clips = {t for _, _, t in audio_renderer.targets(set(audio_renderer.KINDS))}
    orders: list[str] = []

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get("w"), list) and "de" in n:
                orders.append(tasks._say("order", n) or "")
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk([*catalog.lessons(), *catalog.checks(), *catalog.scenarios()])
    assert orders and not set(orders) - clips
    assert not {p[side]["es"] for p in catalog.speech()["pairs"] for side in "ab"} - clips
    examples = Word.objects.exclude(ex_es="").values_list("ex_es", flat=True)
    assert not {w for ex in examples for w in spanish.WORD.findall(ex.lower())} - clips


def test_new_clips_are_found_even_if_the_cache_forgot_the_version(db):
    """Changes after CR 15: Der Zwischenspeicher verdrängt ab rund 300 Einträgen beliebige Schlüssel. Fehlte
    die Audio-Version, galt wieder Version 0 und damit die alte Clip-Liste ohne die neuen Dateien."""
    from django.core.cache import cache

    from apps.content.models import AudioClip
    from apps.content.services import audio

    cache.delete("audio_version")
    assert audio.url_for_text("Frase nueva de prueba.") is None
    AudioClip.objects.create(
        item_kind="sentence", item_id="neu", text="Frase nueva de prueba.", voice="x", hash="ab", file="ab/ab.opus"
    )
    audio.bump()
    assert audio.url_for_text("Frase nueva de prueba.") == "/audio/ab/ab.opus"
    cache.delete("audio_version")  # verdrängt
    assert audio.url_for_text("Frase nueva de prueba.") == "/audio/ab/ab.opus"
