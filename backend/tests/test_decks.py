"""Lernstapel (Aufgabe 19): Pakete mit Karten zu beliebigen Themen. Fremde Stapel dürfen kaputt sein, ohne dass Kurs
oder andere Stapel darunter leiden, und die Lösung verlässt den Server erst nach der Antwort."""

import shutil

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from apps.content.models import Card, ContentImport, Deck, Word
from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, ReviewState
from apps.learning.services import clock, decks, garden

from .conftest import post
from .test_session import answer, server_task

HEAD = """format = 1
id = "{id}"
kind = "deck"
title = "{title}"
version = "0.1.0"
license = "CC0-1.0"
authors = ["Jemand"]
"""
CARDS = """
[[cards]]
id = "kammern"
type = "qa"
q = "Wie viele Kammern hat das Herz?"
a = "Vier"
why = "Zwei Vorhöfe, zwei Hauptkammern."
source = "Skript S. 12"

[[cards]]
id = "aorta"
type = "cloze"
q = "Die größte Arterie heißt ___."
a = ["Aorta", "Hauptschlagader"]
source = "Skript S. 13"

[[cards]]
id = "seite"
type = "choice"
q = "Welche Seite pumpt in den Körper?"
a = "Die linke"
wrong = ["Die rechte", "Beide"]
source = "Skript S. 14"
"""


def write_deck(root, folder="anatomie", cards=CARDS, title="Anatomie", **head):
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    (d / "paket.toml").write_text(HEAD.format(**{"id": folder, "title": title, **head}), encoding="utf-8")
    (d / "karten.toml").write_text(cards, encoding="utf-8")
    return d


@pytest.fixture
def root(tmp_path):
    """packages/ mit dem echten Kurs."""
    skip = shutil.ignore_patterns("tools", "*.yaml", "*.txt")
    shutil.copytree(settings.PACKAGES_DIR / "spanisch", tmp_path / "spanisch", ignore=skip)
    return tmp_path


def run_import(root):
    call_command("import_content", dir=str(root), verbosity=0)
    catalog.invalidate()  # Tests laufen in einer Transaktion, on_commit greift dort nicht


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=clock.today())
    return u


@pytest.fixture
def anatomy(client, user, root):
    write_deck(root)
    run_import(root)
    return user


# ---------- Import ----------


def test_decks_are_imported_next_to_the_course(db, root):
    words = Word.objects.count()
    write_deck(root)
    run_import(root)
    d = Deck.objects.get()
    assert (d.id, d.title, d.version, d.license) == ("anatomie", "Anatomie", "0.1.0", "CC0-1.0")
    assert list(Card.objects.order_by("order").values_list("id", "type")) == [
        ("anatomie:kammern", "qa"),
        ("anatomie:aorta", "cloze"),
        ("anatomie:seite", "choice"),
    ]
    assert Word.objects.count() == words
    assert ContentImport.objects.latest("id").stats["decks"] == 1


def test_second_import_changes_nothing_and_updates_apply(db, root):
    write_deck(root)
    run_import(root)
    run_import(root)
    assert Card.objects.count() == 3
    write_deck(root, cards=CARDS.replace("Vier", "4"), title="Anatomie neu")
    run_import(root)
    assert Deck.objects.get().title == "Anatomie neu" and Card.objects.get(id="anatomie:kammern").data["a"] == ["4"]


BROKEN = [
    ("[[cards", "TOML"),
    ("", "keine Karten"),
    ("cards = 5", "Liste"),
    (CARDS.replace('source = "Skript S. 13"\n', ""), "aorta: source fehlt"),
    (CARDS.replace('a = "Vier"', 'a = ""'), "kammern: a "),
    (CARDS.replace('a = "Vier"', "a = []"), "kammern: a "),
    (CARDS.replace('id = "aorta"', 'id = "kammern"'), "doppelt"),
    (CARDS.replace('id = "aorta"', 'id = "Große Aorta"'), "Karte 2"),
    (CARDS.replace('type = "qa"', 'type = "tanz"'), "tanz"),
    (CARDS.replace("heißt ___.", "heißt."), "___"),
    (CARDS.replace("heißt ___.", "heißt ___ oder ___."), "___"),
    (CARDS.replace('wrong = ["Die rechte", "Beide"]', "wrong = []"), "seite: wrong"),
    (CARDS.replace('"Beide"', '"Die linke"'), "seite: wrong"),
    (CARDS.replace("Vier", "x" * 1001), "kammern: a "),
    (CARDS.replace("Vier", "x\\u0000y"), "Nullzeichen"),
    (CARDS.replace('q = "Wie viele Kammern hat das Herz?"\n', ""), "kammern: q fehlt"),
    (CARDS.replace('q = "Wie viele', 'frage = "Wie viele'), "unbekanntes Feld „frage“"),
    (CARDS.replace('why = "Zwei', 'warum = "Zwei'), "warum"),
]


@pytest.mark.parametrize("cards, says", BROKEN)
def test_a_broken_deck_is_skipped_with_a_reason(db, root, capsys, cards, says):
    write_deck(root)
    write_deck(root, "bio", title="Bio")
    run_import(root)
    write_deck(root, cards=cards)
    write_deck(root, "chemie", title="Chemie")
    run_import(root)
    err = capsys.readouterr().err
    assert "anatomie" in err and "karten.toml" in err and says in err
    assert set(Deck.objects.values_list("id", flat=True)) == {"anatomie", "bio", "chemie"}  # alter Stand bleibt
    assert Card.objects.filter(deck_id="anatomie").count() == 3
    skipped = ContentImport.objects.latest("id").stats["skipped"]
    assert len(skipped) == 1 and says in skipped[0]


def test_broken_manifest_does_not_remove_decks(db, root):
    write_deck(root)
    run_import(root)
    (root / "anatomie" / "paket.toml").write_text("kaputt", encoding="utf-8")
    run_import(root)
    assert Deck.objects.count() == 1 and Word.objects.count() > 5000


def test_missing_cards_file_is_reported(db, root, capsys):
    write_deck(root)
    (root / "anatomie" / "karten.toml").unlink()
    run_import(root)
    assert "karten.toml" in capsys.readouterr().err and not Deck.objects.exists()


def test_a_broken_course_still_stops_the_import(db, root):
    write_deck(root)
    (root / "spanisch" / "clusters.json").write_text("{}", encoding="utf-8")
    with pytest.raises(CommandError, match="clusters"):
        run_import(root)
    assert not Deck.objects.exists()


def test_the_template_is_ignored_but_works_when_copied(db, root, client):
    template = settings.PACKAGES_DIR / "_vorlage"
    shutil.copytree(template, root / "_vorlage")
    run_import(root)
    assert not Deck.objects.exists()
    shutil.copytree(template, root / "mein-stapel")
    run_import(root)
    assert set(Card.objects.values_list("type", flat=True)) == {"qa", "cloze", "choice"}
    assert ContentImport.objects.latest("id").stats["skipped"] == []


# ---------- Lernen ----------


def start(client, deck="anatomie"):
    return post(client, "/api/learning/sessions", {"kind": "deck", "deck": deck})


def solve_card(client, sid, i, right=True):
    t = server_task(sid, i)
    it = t["item"]
    if t["type"] == "qa":
        assert answer(client, sid, i, {"show": True}).json()["feedback"]["exact"] == it["a"][0]
        return answer(client, sid, i, {"knew": right})
    if t["type"] == "cloze":
        return answer(client, sid, i, {"text": it["a"][0] if right else "Leber"})
    return answer(client, sid, i, {"o": it["a"] if right else (it["a"] + 1) % len(it["o"])})


def test_overview(client, anatomy):
    r = client.get("/api/learning/decks").json()
    assert r["decks"] == [
        {
            "id": "anatomie",
            "title": "Anatomie",
            "license": "CC0-1.0",
            "authors": ["Jemand"],
            "total": 3,
            "new": 3,
            "due": 0,
            "stages": [0, 0, 0, 0],
        }
    ]
    assert r["problems"] == []


def test_solution_stays_on_the_server_until_answered(client, anatomy):
    s = start(client).json()
    assert s["kind"] == "deck" and s["deck"] == {"id": "anatomie", "title": "Anatomie"}
    text = str(s["tasks"])
    for secret in ("Vier", "Vorhöfe", "Aorta", "Hauptschlagader", "aorta", "kammern", "Skript"):
        assert secret not in text, secret
    choice = next(t for t in s["tasks"] if t["type"] == "pick")
    assert sorted(choice["item"]["o"]) == ["Beide", "Die linke", "Die rechte"] and "a" not in choice["item"]
    i = next(k for k, t in enumerate(s["tasks"]) if t["type"] == "qa")
    for k in range(i):
        solve_card(client, s["id"], k)
    r = answer(client, s["id"], i, {"show": True}).json()
    assert r["done"] is False and r["ok"] is None and r["feedback"]["exact"] == "Vier"
    assert r["feedback"]["note"] == "Quelle: Skript S. 12"
    again = client.get(f"/api/learning/sessions/{s['id']}").json()["tasks"][i]["item"]  # nach Neuladen aufgedeckt
    assert again["exact"] == "Vier" and "a" not in again


def test_knowing_needs_a_look_first(client, anatomy):
    s = start(client).json()
    i = next(k for k, t in enumerate(s["tasks"]) if t["type"] == "qa")
    for k in range(i):
        solve_card(client, s["id"], k)
    assert answer(client, s["id"], i, {"knew": True}).status_code == 422


def test_cards_grow_like_words(client, anatomy):
    s = start(client).json()
    for i in range(3):
        r = solve_card(client, s["id"], i).json()
    assert r["finished"] is True and r["result"]["left"] == 0
    cards = ReviewState.objects.filter(user=anatomy, item_kind="card")
    assert set(cards.values_list("item_id", "interval")) == {
        ("anatomie:kammern", 1),
        ("anatomie:aorta", 1),
        ("anatomie:seite", 1),
    }
    d = client.get("/api/learning/decks").json()["decks"][0]
    assert (d["new"], d["due"], d["stages"]) == (0, 0, [3, 0, 0, 0])
    assert start(client).status_code == 409  # heute nichts mehr


def test_wrong_card_comes_again_and_stays_due(client, anatomy):
    s = start(client).json()
    r = solve_card(client, s["id"], 0, right=False).json()
    assert r["ok"] is False and r["done"] is True and r["inserted"] == 1 and r["feedback"]["note"].startswith("Quelle")
    assert client.get("/api/learning/decks").json()["decks"][0]["due"] == 1


@pytest.mark.parametrize(
    "typed, ok, near",
    [
        ("aorta", True, False),
        (" Die Aorta! ", False, False),
        ("Aorte", False, True),
        ("HAUPTSCHLAGADER", True, False),
        ("Vene", False, False),
    ],
)
def test_cloze_recognizes_near_misses(typed, ok, near):
    r = decks.check_cloze(typed, ["Aorta", "Hauptschlagader"])
    assert (r["ok"], r["near"]) == (ok, near)


@pytest.mark.parametrize(
    "typed, answers, ok", [("1789", ["1798"], False), ("ab", ["ac"], False), ("3,5", ["3,5"], True)]
)
def test_numbers_and_short_answers_are_exact(typed, answers, ok):
    assert decks.check_cloze(typed, answers)["ok"] is ok


def test_new_cards_come_in_small_portions(client, user, root):
    many = "".join(CARDS.split("[[cards]]")[1].join(["[[cards]]", ""]).replace("kammern", f"k{n}") for n in range(40))
    write_deck(root, cards=many)
    run_import(root)
    s = start(client).json()
    assert len(s["tasks"]) == decks.NEW_CARDS == 10
    assert start(client).json()["id"] == s["id"]


def test_due_cards_do_not_touch_the_daily_session(client, anatomy):
    for n in ("kammern", "aorta", "seite", "geloescht"):
        ReviewState.objects.create(
            user=anatomy, item_kind="card", item_id=f"anatomie:{n}", skill="recognize", due=clock.day_offset(0)
        )
    t = client.get("/api/learning/today").json()
    assert t["plan"]["due"] == 0 and garden.count_due(anatomy) == 0
    assert t["free"] == {"forms": 0, "decks": 3}  # gelöschte Karten zählen nicht
    assert client.get("/api/progress/overview").json()["memory"]["total"] == 0  # Gedächtnis zeigt den Kurs


def test_progress_survives_a_deck_that_comes_back(client, anatomy, root):
    s = start(client).json()
    solve_card(client, s["id"], 0)
    shutil.move(root / "anatomie", root / "_weg")
    run_import(root)
    assert client.get("/api/learning/decks").json()["decks"] == []
    assert start(client).status_code == 404
    assert solve_card(client, s["id"], 1).status_code == 200  # angefangene Runde geht zu Ende
    assert client.get(f"/api/learning/sessions/{s['id']}").json()["deck"]["title"] == "anatomie"
    shutil.move(root / "_weg", root / "anatomie")
    run_import(root)
    assert client.get("/api/learning/decks").json()["decks"][0]["new"] == 1


def test_only_admins_see_import_problems(client, user, root):
    write_deck(root, cards="x")
    run_import(root)
    assert client.get("/api/learning/decks").json()["problems"] == []
    get_user_model().objects.filter(id=user.id).update(is_staff=True)
    assert "karten.toml" in client.get("/api/learning/decks").json()["problems"][0]


def test_unknown_deck_is_404(client, user):
    assert start(client, "gibtsnicht").status_code == 404
    assert LearnSession.objects.count() == 0


# ---------- Regressionen aus dem Review ----------


@pytest.mark.parametrize("second, ok", [("Hypertonie", True), ("Hypotonie", False), ("Hypertoni", False)])
def test_near_miss_gets_one_more_try_and_never_counts_as_right(client, user, root, second, ok):
    """„Hypotonie“ statt „Hypertonie“ sieht aus wie ein Tippfehler, ist aber das Gegenteil."""
    write_deck(
        root, cards='[[cards]]\nid = "k"\ntype = "cloze"\nq = "Bluthochdruck: ___"\na = "Hypertonie"\nsource = "S."\n'
    )
    run_import(root)
    sid = start(client).json()["id"]
    r = answer(client, sid, 0, {"text": "Hypotonie"}).json()
    assert (r["ok"], r["done"]) == (False, False)
    assert r["feedback"]["hint"] and "Hypertonie" not in str(r)  # Hinweis ohne Lösung
    assert not ReviewState.objects.filter(user=user, item_kind="card").exists()
    r = answer(client, sid, 0, {"text": second}).json()
    assert (r["ok"], r["done"], r["feedback"]["exact"]) == (ok, True, "Hypertonie")
    assert LearnSession.objects.get(id=sid).stats["total"] == 1
    assert ReviewState.objects.get(user=user, item_kind="card").last_grade == (1 if ok else 0)


@pytest.mark.parametrize(
    "head, says",
    [
        ({"title": "x" * 201}, "title"),
        ({"title": "a\\u0000b"}, "title"),
        ({"license": "x" * 81}, "license"),
        ({"authors": "x" * 201}, "authors"),
        ({"authors": "a\\u0000b"}, "authors"),
    ],
)
def test_unstorable_manifest_skips_only_this_deck(db, root, capsys, head, says):
    """Titel mit 201 Zeichen ergab einen Datenbankfehler, der auch Kurs und andere Stapel aufhielt."""
    d = write_deck(root)
    old = {"title": "Anatomie", "license": "CC0-1.0", "authors": "Jemand"}
    text = (d / "paket.toml").read_text(encoding="utf-8")
    for key, value in head.items():
        text = text.replace(f'"{old[key]}"', f'"{value}"')
    (d / "paket.toml").write_text(text, encoding="utf-8")
    write_deck(root, "bio", title="Bio")
    run_import(root)
    err = capsys.readouterr().err
    assert "paket.toml" in err and says in err
    assert list(Deck.objects.values_list("id", flat=True)) == ["bio"] and Word.objects.count() > 5000


def big_deck(root, n):
    one = '[[cards]]\nid = "k{0}"\ntype = "qa"\nq = "Frage {0}"\na = "Antwort"\nsource = "S."\n'
    write_deck(root, cards="".join(one.format(k) for k in range(n)))
    run_import(root)


def test_result_keeps_due_and_new_apart(client, user, root):
    """Nach einer Runde mit 10 neuen Karten stand da „Heute noch dran: 36“, fällig waren 6."""
    big_deck(root, 40)
    sid, i, r = start(client).json()["id"], 0, {"finished": False}
    while not r["finished"]:
        r = solve_card(client, sid, i, right=i >= 6).json()
        i += 1
    assert (r["result"]["left"], r["result"]["new"]) == (6, 30)


def test_decks_do_not_change_the_spanish_hit_rate(client, anatomy):
    s = start(client).json()
    for i in range(3):
        solve_card(client, s["id"], i, right=False)
    assert client.get("/api/progress/overview").json()["numbers"]["rate"] is None
    s = post(client, "/api/learning/sessions", {"kind": "forms", "code": "pres", "scope": "all"}).json()
    answer(client, s["id"], 0, {"text": server_task(s["id"], 0)["item"]["a"][0]})
    assert client.get("/api/progress/overview").json()["numbers"]["rate"] == 100


def test_files_saved_as_utf8_with_bom(db, root, capsys):
    """Windows-Programme setzen gern ein unsichtbares Zeichen an den Dateianfang (BOM)."""
    d = write_deck(root)
    for name in ("paket.toml", "karten.toml"):
        (d / name).write_bytes(b"\xef\xbb\xbf" + (d / name).read_bytes())
    run_import(root)
    assert Card.objects.count() == 3 and "Übersprungen" not in capsys.readouterr().err
