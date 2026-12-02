from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema

from apps.content.models import GameSlot
from apps.learning.services import record
from apps.progress import services as progress

from . import rounds
from .models import Attempt, GameSession

router = Router(tags=["games"])


class AttemptIn(Schema):
    item_id: str
    correct: bool
    answer: str = ""
    ms: int = 0


class FinishIn(Schema):
    attempts: list[AttemptIn]
    duration_ms: int = 0


@router.post("/slots/{slot_id}/round")
def new_round(request, slot_id: int, tier: int = 1):
    slot = get_object_or_404(GameSlot.objects.select_related("game"), id=slot_id)
    if tier not in slot.tiers:
        tier = slot.tiers[0]
    if slot.game_id not in rounds.IMPLEMENTED:
        return {"session_id": None, "game": slot.game_id, "name": slot.game.name, "tier": tier,
                "implemented": False, "items": [], "params": slot.params}
    items = rounds.build(slot, tier, request.user)
    s = GameSession.objects.create(user=request.user, slot=slot, game=slot.game_id,
                                   cluster=slot.cluster_id, tier=tier, total=len(items))
    return {"session_id": s.id, "game": slot.game_id, "name": slot.game.name, "focus": slot.focus,
            "tier": tier, "implemented": True, "params": slot.params, "items": items}


@router.post("/sessions/{sid}/finish")
def finish(request, sid: int, data: FinishIn):
    s = get_object_or_404(GameSession, id=sid, user=request.user)
    if s.finished:
        return {"detail": "schon abgeschlossen", "correct": s.correct, "total": s.total}
    Attempt.objects.bulk_create([Attempt(session=s, item_id=a.item_id, correct=a.correct,
                                         answer=a.answer[:300], ms=a.ms) for a in data.attempts])
    kind = rounds.ITEM_KIND.get(s.game, "word")
    for a in data.attempts:
        record(request.user, kind, a.item_id, 2 if a.correct else 0)
    progress.invalidate(request.user)
    s.correct = sum(a.correct for a in data.attempts)
    s.total = len(data.attempts)
    s.duration_ms = data.duration_ms
    s.finished = timezone.now()
    s.save()
    best = (GameSession.objects.filter(user=request.user, game=s.game, cluster=s.cluster, tier=s.tier,
                                       finished__isnull=False).aggregate(m=Max("correct"))["m"]) or 0
    return {"correct": s.correct, "total": s.total, "best": best,
            "wrong": [a.item_id for a in data.attempts if not a.correct]}
