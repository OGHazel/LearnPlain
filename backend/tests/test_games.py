import pytest

from apps.content.models import GameSlot
from apps.learning.models import ReviewState

from .conftest import post


@pytest.mark.parametrize(
    "game,cluster",
    [("artikel_swipe", "A1-K1"), ("ff_falle", "A1-K3"), ("satzpuzzle", "A1-K3"), ("satzpuzzle", "C1-K17")],
)
def test_round_and_finish(client, game, cluster):
    slot = GameSlot.objects.filter(game_id=game, cluster_id=cluster).first()
    r = post(client, f"/api/games/slots/{slot.id}/round?tier={slot.tiers[0]}").json()
    assert r["implemented"] and len(r["items"]) >= 5, r
    it = r["items"][0]
    if game == "artikel_swipe":
        assert it["article"] in ("el", "la") and not it["word"].startswith(("el ", "la "))
    if game == "satzpuzzle":
        assert set(it["solution"]) <= set(it["tiles"])
    attempts = [{"item_id": x["id"], "correct": i % 2 == 0} for i, x in enumerate(r["items"])]
    res = post(client, f"/api/games/sessions/{r['session_id']}/finish", {"attempts": attempts}).json()
    assert res["total"] == len(attempts) and res["correct"] == (len(attempts) + 1) // 2
    assert ReviewState.objects.count() == len(attempts)
    summ = client.get("/api/progress/summary").json()
    if game != "satzpuzzle":
        assert next(c for c in summ["clusters"] if c["id"] == cluster)["seen"] >= 1


def test_puzzle_traps_not_in_solution(client):
    slot = GameSlot.objects.get(game_id="satzpuzzle", cluster_id="B2-K13")
    for it in post(client, f"/api/games/slots/{slot.id}/round?tier=1").json()["items"]:
        extra = [t for t in it["tiles"] if t not in it["solution"]]
        assert all(t.lower() not in [s.lower() for s in it["solution"]] for t in extra)


def test_unplayable_game_and_missing_slot(client):
    slot = GameSlot.objects.filter(game_id="dialog_abzweig").first()
    r = post(client, f"/api/games/slots/{slot.id}/round").json()
    assert r["implemented"] is False and r["session_id"] is None
    assert post(client, "/api/games/slots/999999/round").status_code == 404


def test_progress_cache_updates(client):
    before = client.get("/api/progress/summary").json()
    slot = GameSlot.objects.filter(game_id="artikel_swipe", cluster_id="A1-K1").first()
    r = post(client, f"/api/games/slots/{slot.id}/round?tier=1").json()
    post(
        client,
        f"/api/games/sessions/{r['session_id']}/finish",
        {"attempts": [{"item_id": r["items"][0]["id"], "correct": True}]},
    )
    after = client.get("/api/progress/summary").json()
    a1 = lambda s: next(c for c in s["clusters"] if c["id"] == "A1-K1")  # noqa: E731
    assert a1(after)["rounds"] == a1(before)["rounds"] + 1


# ---------- Regressionen aus dem Review von PR #1 ----------


def new_round(client, game="artikel_swipe", cluster="A1-K1"):
    slot = GameSlot.objects.filter(game_id=game, cluster_id=cluster).first()
    return post(client, f"/api/games/slots/{slot.id}/round?tier=1").json()


@pytest.mark.parametrize(
    "attempt",
    [
        {"item_id": "erfunden-1", "correct": True},  # nicht in der Runde ausgeliefert
        {"item_id": "x" * 200, "correct": True},  # zu lang
        {"item_id": "mesa", "correct": True, "ms": -5},  # negative Zeit
    ],
)
def test_finish_rejects_foreign_or_invalid_attempts(client, attempt):
    r = new_round(client)
    res = post(client, f"/api/games/sessions/{r['session_id']}/finish", {"attempts": [attempt]})
    assert res.status_code == 422
    assert not ReviewState.objects.exists()


def test_finish_rejects_more_attempts_than_items(client):
    r = new_round(client)
    attempts = [{"item_id": x["id"], "correct": True} for x in r["items"]] * 2
    res = post(client, f"/api/games/sessions/{r['session_id']}/finish", {"attempts": attempts})
    assert res.status_code == 422


def test_finish_twice_counts_once(client):
    r = new_round(client)
    attempts = [{"item_id": x["id"], "correct": True} for x in r["items"][:3]]
    url = f"/api/games/sessions/{r['session_id']}/finish"
    assert post(client, url, {"attempts": attempts}).status_code == 200
    assert post(client, url, {"attempts": attempts}).status_code == 200
    from apps.games.models import Attempt

    assert Attempt.objects.count() == 3
    assert all(s.reps == 1 for s in ReviewState.objects.all())


@pytest.mark.parametrize(
    "body",
    [
        {"item_kind": "k" * 40, "item_id": "mesa", "grade": 2},
        {"item_kind": "word", "item_id": "x" * 200, "grade": 2},
        {"item_kind": "word", "item_id": "mesa", "grade": 9},
    ],
)
def test_review_endpoint_validates_input(client, body):
    assert post(client, "/api/learning/review", body).status_code == 422
