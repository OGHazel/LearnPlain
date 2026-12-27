"""Wortgarten: Die Tagessitzung nimmt höchstens zwölf Wörter, alle übrigen fälligen stehen im Wörterbuch bereit.
Mehr Wörter heißt mehr Wiederholungen, und das zeigt die App ehrlich."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock, planner, reviews, session_builder

from .conftest import post
from .test_session import answer, server_task

DAY = date.today()


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY)
    return u


def plant(user, n, interval=0.0, late=0, skills=("recognize", "produce"), start=0):
    ids = [w["id"] for w in catalog.words().values() if w["wt"] == "N"][start : start + n]
    for wid in ids:
        for skill in skills:
            ReviewState.objects.create(
                user=user, item_kind="word", item_id=wid, skill=skill, interval=interval, due=clock.day_offset(-late)
            )
    return ids


def garden(client):
    return client.get("/api/learning/garden").json()


def words_in(session_id, n):
    return [
        t["item"]["id"] for i in range(n) if (t := server_task(session_id, i))["type"] in ("vflip", "vtype", "vsay")
    ]


def test_daily_session_takes_twelve_words(client, user):
    plant(user, 40)
    s = post(client, "/api/learning/sessions").json()
    warm = [t for t in s["tasks"] if t["ch"] == "warm"]
    ids = words_in(s["id"], len(warm))
    assert len(ids) == len(set(ids)) == session_builder.DAILY_WORDS == 12  # jedes Wort nur einmal


def test_spoken_words_count_towards_the_twelve(client, user):
    plant(user, 40)
    s = post(client, "/api/learning/sessions", {"speak": True}).json()
    assert len(words_in(s["id"], sum(t["ch"] == "warm" for t in s["tasks"]))) == 12


def test_a_big_garden_does_not_block_new_lessons(client, user):
    plant(user, 100)
    plan = planner.plan(user, LearnerProfile.objects.get(user=user))
    assert plan["kind"] == "lesson"
    assert plan["due"] == plan["due_words"] == 12 and plan["more_words"] == 88


def test_dictionary_shows_the_real_number(client, user):
    plant(user, 30)
    plant(user, 5, interval=4, start=30)
    plant(user, 3, interval=10, start=35)
    plant(user, 2, interval=40, start=38)
    g = garden(client)
    assert g["stages"] == [30, 5, 3, 2] and g["total"] == 40
    assert g["due"] == 40 and g["daily"] == 12


def test_a_word_is_as_big_as_its_weaker_skill(client, user):
    wid = plant(user, 1, interval=30, skills=("recognize",))[0]
    ReviewState.objects.create(user=user, item_kind="word", item_id=wid, skill="produce", interval=1)
    assert garden(client)["stages"] == [1, 0, 0, 0]


def test_more_words_mean_more_repetitions(client, user):
    """Setzlinge kosten fast täglich eine Wiederholung, große Bäume kaum noch."""
    plant(user, 10, interval=1)
    seedlings = garden(client)["per_day"]
    ReviewState.objects.update(interval=40)
    trees = garden(client)["per_day"]
    assert seedlings == 10 and trees == 1  # jedes Wort höchstens einmal am Tag
    assert garden(client)["total"] == 10


def test_empty_garden(client, user):
    assert garden(client) == {"stages": [0, 0, 0, 0], "total": 0, "due": 0, "daily": 12, "round": 20, "per_day": 0}


def test_practice_round_from_the_dictionary(client, user):
    plant(user, 30)
    s = post(client, "/api/learning/sessions", {"kind": "words"}).json()
    assert s["kind"] == "words" and len(s["tasks"]) == session_builder.WORD_ROUND == 20
    again = post(client, "/api/learning/sessions", {"kind": "words"}).json()
    assert again["id"] == s["id"]  # angefangene Runde geht weiter
    r = None
    for i in range(20):
        t = server_task(s["id"], i)
        value = {"knew": True} if t["type"] == "vflip" else {"text": t["item"]["a"][0]}
        r = answer(client, s["id"], i, value).json()
    assert r["finished"] is True and r["result"]["words_left"] == 10  # jedes Wort höchstens einmal am Tag
    assert ReviewState.objects.filter(user=user, reps=1).count() == 20
    # die Tagessitzung bleibt davon unberührt
    assert post(client, "/api/learning/sessions").json()["kind"] == "lesson"


def test_a_failed_word_stays_due(client, user):
    plant(user, 1)
    s = post(client, "/api/learning/sessions", {"kind": "words"}).json()
    r = answer(client, s["id"], 0, {"knew": False}).json()
    i = 1
    while not r["finished"]:  # die Wiederholung in derselben Runde geht auch daneben
        r = answer(client, s["id"], i, {"knew": False}).json()
        i += 1
    assert garden(client)["due"] == 1


def test_tomorrow_shows_what_the_session_will_take(client, user):
    plant(user, 40)
    ReviewState.objects.create(user=user, item_kind="rule", item_id="L01:0", skill="rule", due=clock.day_offset(1))
    assert client.get("/api/learning/today").json()["due_tomorrow"] == 13


def test_practice_without_due_words(client, user):
    r = post(client, "/api/learning/sessions", {"kind": "words"})
    assert r.status_code == 409 and "gegossen" in r.json()["detail"]


def test_long_overdue_seedlings_come_first(client, user):
    trees = plant(user, 12, interval=40, late=1)
    young = plant(user, 12, interval=1, late=3, start=12)
    picked = [st.item_id for st in session_builder.due_words(user, 12)]
    assert set(picked) == set(young) and not set(picked) & set(trees)


def test_tapped_words_are_due_tomorrow_however_many(client, user, monkeypatch):
    for w in [w for w in catalog.words().values() if w["wt"] == "N" and w["es"].count(" ") == 1][:40]:
        post(client, "/api/learning/taps", {"form": w["es"].split(" ")[1]})
    monkeypatch.setattr(clock, "today", lambda: DAY + timedelta(days=1))
    g = garden(client)
    assert g["due"] == g["total"] > 30


def finish_round(client, sid):
    while not (r := answer_right(client, sid)).get("finished"):
        pass
    return r


def answer_right(client, sid):
    pos = LearnSession.objects.get(id=sid).pos
    t = server_task(sid, pos)
    value = {"knew": True} if t["type"] == "vflip" else {"text": t["item"]["a"][0]}
    return answer(client, sid, pos, value).json()


def test_a_word_round_does_not_close_the_day(client, user):
    """Regression (Review): Nach einer Wortrunde stand auf „Heute“ „Geschafft!“ ohne Weg zur Tageslektion."""
    plant(user, 5)
    finish_round(client, post(client, "/api/learning/sessions", {"kind": "words"}).json()["id"])
    t = client.get("/api/learning/today").json()
    assert t["done"] is False and t["week"]["count"] == 1  # zählt als Lerntag, aber nicht als Tagessitzung
    daily = post(client, "/api/learning/sessions").json()
    assert client.get("/api/learning/today").json()["done"] is False  # nur angefangen
    LearnSession.objects.filter(id=daily["id"]).update(finished_at=clock.day_offset(0))
    assert client.get("/api/learning/today").json()["done"] is True


def test_looked_up_words_do_not_race_away(client, user):
    """Regression (Review): Antippen zog die Wiederholung vor, die richtige Antwort vervielfachte trotzdem den alten
    Abstand (20 -> 50 -> 125 Tage in drei Tagen)."""
    st = ReviewState.objects.create(
        user=user, item_kind="word", item_id="mesa", interval=20, reps=4, due=clock.day_offset(19)
    )
    post(client, "/api/learning/taps", {"form": "mesa"})
    for days_ago, want in ((0, 20), (1, 21.5), (10, 35), (20, 50)):  # so lange liegt die letzte Wiederholung zurück
        ReviewState.objects.filter(id=st.id).update(
            interval=20, reps=4, ease=2.5, updated=clock.day_offset(-days_ago), due=clock.day_offset(0)
        )
        assert reviews.record(user, "word", "mesa", 2)["interval"] == want


def test_daily_practice_still_grows_a_tree(client, user):
    """Regression (Review): Wer ein Wort täglich richtig übte, blieb für immer bei drei Tagen Abstand."""
    plant(user, 1, skills=("recognize",))
    st = ReviewState.objects.get(user=user)
    seen = []
    for _ in range(16):
        seen.append(reviews.record(user, "word", st.item_id, 2)["interval"])
        ReviewState.objects.filter(id=st.id).update(updated=clock.day_offset(-1))
    assert seen[:4] == [1, 3, 4.5, 6]
    assert seen == sorted(seen) and 21 <= seen[-1] <= 25  # nach gut zwei Wochen täglicher Übung ein großer Baum


def test_same_day_repetition_does_not_grow_a_seedling(client, user):
    plant(user, 1, skills=("recognize",))
    wid = ReviewState.objects.get(user=user).item_id
    assert [reviews.record(user, "word", wid, 2)["interval"] for _ in range(3)] == [1, 1, 1]
    ReviewState.objects.update(updated=clock.day_offset(-1))
    assert reviews.record(user, "word", wid, 2)["interval"] == 3


def warm_words(sid):
    s = LearnSession.objects.get(id=sid)
    return [t["item"]["id"] for t in s.tasks[s.pos :] if t.get("review") and t["type"] in ("vflip", "vtype")]


def water(user, ids):
    for wid in ids:
        reviews.record(user, "word", wid, 2)


def test_resumed_round_skips_words_answered_elsewhere(client, user):
    """Regression (Review): Eine pausierte Runde fragte die Wörter der Tagessitzung noch einmal ab."""
    ids = plant(user, 12, skills=("recognize",))
    sid = post(client, "/api/learning/sessions", {"kind": "words"}).json()["id"]
    first = server_task(sid, 0)["item"]["id"]
    answer_right(client, sid)
    done = [i for i in ids if i != first][:8]
    water(user, done)
    s = post(client, "/api/learning/sessions", {"kind": "words"}).json()
    assert s["id"] == sid and s["pos"] == 1 and len(s["tasks"]) == 4
    assert set(warm_words(sid)) == set(ids) - set(done) - {first}
    assert finish_round(client, sid)["result"]["words_left"] == 0


@pytest.mark.parametrize("answered", [0, 1])
def test_round_with_nothing_left_makes_room_for_a_new_one(client, user, answered):
    ids = plant(user, 3, skills=("recognize",))
    sid = post(client, "/api/learning/sessions", {"kind": "words"}).json()["id"]
    for _ in range(answered):
        answer_right(client, sid)
    water(user, ids)
    assert post(client, "/api/learning/sessions", {"kind": "words"}).status_code == 409  # nichts mehr zu üben
    more = plant(user, 2, skills=("recognize",), start=3)
    s = post(client, "/api/learning/sessions", {"kind": "words"}).json()
    assert s["id"] != sid and s["pos"] == 0 and set(warm_words(s["id"])) == set(more)


def test_resumed_daily_session_skips_words_answered_in_a_round(client, user):
    plant(user, 12, skills=("recognize",))
    sid = post(client, "/api/learning/sessions").json()["id"]
    words = warm_words(sid)
    water(user, words[:10])
    s = post(client, "/api/learning/sessions").json()
    assert s["id"] == sid and warm_words(sid) == words[10:]
    assert {t["ch"] for t in s["tasks"]} >= {"neu", "practice", "apply"}  # die Lektion bleibt vollständig


def test_all_pages_tell_the_same_numbers(client, user):
    """Regression (Review): 30 fällige Wörter waren auf „Fortschritt“ 60; 40 Regelkarten wurden angekündigt, 15 kamen."""
    plant(user, 30)
    for k in range(40):
        ReviewState.objects.create(
            user=user, item_kind="rule", item_id=f"L01:{k}", skill="rule", due=clock.day_offset(0)
        )
    ReviewState.objects.create(user=user, item_kind="sentence", item_id="p1", due=clock.day_offset(0))  # nur Spiele
    t = client.get("/api/learning/today").json()
    assert t["plan"]["due"] == t["due_tomorrow"] == 15 + 12
    assert garden(client)["due"] == 30
    assert client.get("/api/progress/summary").json()["due"] == 30 + 40


def test_progress_counts_due_cards_fresh_each_day(client, user, monkeypatch):
    plant(user, 3, late=-1)
    assert client.get("/api/progress/summary").json()["due"] == 0
    monkeypatch.setattr(clock, "today", lambda: DAY + timedelta(days=1))
    assert client.get("/api/progress/summary").json()["due"] == 3


def test_resumed_daily_session_skips_spoken_words_too(client, user):
    """Regression (Review): Die zwei gesprochenen Wörter kamen beim Fortsetzen trotzdem noch einmal."""
    plant(user, 12, skills=("recognize",))
    said = lambda sid: [t["item"]["id"] for t in LearnSession.objects.get(id=sid).tasks if t["type"] == "vsay"]  # noqa: E731
    sid = post(client, "/api/learning/sessions", {"speak": True}).json()["id"]
    first, second = said(sid)
    water(user, [first])
    assert post(client, "/api/learning/sessions", {"speak": True}).json()["id"] == sid
    assert said(sid) == [second]


def test_resumed_daily_session_keeps_spoken_words_that_were_never_due(client, user):
    ReviewState.objects.create(user=user, item_kind="word", item_id="mesa", interval=9, reps=3, due=clock.day_offset(5))
    speak = {"speak": True}
    a = post(client, "/api/learning/sessions", speak).json()
    b = post(client, "/api/learning/sessions", speak).json()
    assert sum(t["type"] == "vsay" for t in a["tasks"]) == sum(t["type"] == "vsay" for t in b["tasks"]) == 1


def open_rule_cards(sid):
    s = LearnSession.objects.get(id=sid)
    return [t["item"]["card"] for t in s.tasks[s.pos :] if t["type"] == "review"]


@pytest.mark.parametrize("start", [{}, {"kind": "scenario", "scenario": "A1-K1-S2"}])
def test_resumed_session_skips_rules_practiced_elsewhere(client, user, start):
    """Regression (Review): Nach „Üben“ am Spickzettel kamen dieselben Regelkarten in der offenen Sitzung noch einmal."""
    LessonState.objects.create(user=user, lesson_id="L02", status=LessonState.LEARNED, day=DAY)
    for n in range(4):
        reviews.add_new(user, "rule", f"L02:{n}", reviews.RULE, clock.day_offset(0))
    sid = post(client, "/api/learning/sessions", start).json()["id"]
    cards = open_rule_cards(sid)
    assert len(cards) == 4
    for card in cards[:2]:
        reviews.record(user, "rule", card, 2, reviews.RULE)
    reviews.record(user, "rule", cards[2], 0, reviews.RULE)  # falsch: bleibt dran
    s = post(client, "/api/learning/sessions", start).json()
    assert s["id"] == sid and open_rule_cards(sid) == cards[2:]
    assert "apply" in s["chapters"] or start  # der Rest der Sitzung bleibt
