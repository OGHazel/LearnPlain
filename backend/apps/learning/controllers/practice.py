"""Zusatzübungen neben der Tagessitzung: Tempo-Runde und Zeitraffer des Plans."""

from ninja import Query, Router
from ninja.errors import HttpError

from ..schemas import SpeedIn
from ..services import simulation, speed

router = Router(tags=["learning"])


@router.post("/speed")
def new_speed_round(request):
    try:
        return speed.new_round(request.user)
    except speed.NotReady as ex:
        raise HttpError(409, "Die Tempo-Runde gibt es ab zwei gelernten Lektionen.") from ex


@router.post("/speed/{run_id}")
def finish_speed_round(request, run_id: int, data: SpeedIn):
    try:
        return speed.finish(request.user, run_id, data.answers)
    except LookupError as ex:
        raise HttpError(404, "Runde nicht gefunden.") from ex
    except speed.Finished as ex:
        raise HttpError(409, "Diese Runde ist schon gewertet.") from ex
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex


@router.get("/simulation")
def simulate(request, days: int = Query(21, ge=1, le=simulation.MAX_DAYS)):
    try:
        return simulation.simulate(request.user, days)
    except simulation.NotPlaced as ex:
        raise HttpError(409, "Bitte zuerst die Einstufung machen.") from ex
