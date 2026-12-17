from ninja import Router
from ninja.errors import HttpError

from ..schemas import FinishIn, FinishOut, RoundOut
from ..services import sessions

router = Router(tags=["games"])


@router.post("/slots/{slot_id}/round", response=RoundOut)
def new_round(request, slot_id: int, tier: int = 1):
    try:
        return sessions.start_round(request.user, slot_id, tier)
    except sessions.NotFound as ex:
        raise HttpError(404, str(ex)) from ex


@router.post("/sessions/{sid}/finish", response=FinishOut)
def finish(request, sid: int, data: FinishIn):
    try:
        return sessions.finish(request.user, sid, [a.dict() for a in data.attempts], data.duration_ms)
    except sessions.NotFound as ex:
        raise HttpError(404, str(ex)) from ex
    except sessions.Invalid as ex:
        raise HttpError(422, str(ex)) from ex
