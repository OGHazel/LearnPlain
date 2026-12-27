"""Einstufung und Tagesplan."""

from ninja import Router
from ninja.errors import HttpError

from ..schemas import PlacementIn, PlacementOut, PlacementNextOut
from ..services import placement, planner, sessions

router = Router(tags=["learning"])


@router.get("/today")
def today(request):
    return planner.today(request.user)


@router.get("/lessons")
def lessons(request):
    return planner.lessons_with_status(request.user)


@router.post("/lessons/{lesson_id}/repeat")
def repeat_lesson(request, lesson_id: str):
    try:
        return sessions.repeat_lesson(request.user, lesson_id[:16])
    except LookupError as ex:
        raise HttpError(404, "Lektion nicht gefunden.") from ex
    except sessions.Conflict as ex:
        raise HttpError(409, str(ex)) from ex


@router.post("/placement/next", response=PlacementNextOut)
def placement_next(request, data: PlacementIn):
    try:
        return placement.next_question(request.user, data.answers, data.mode)
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex


@router.post("/placement", response=PlacementOut)
def place(request, data: PlacementIn):
    try:
        return placement.place(request.user, data.answers, data.mode)
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex
    except placement.AlreadyPlaced as ex:
        raise HttpError(409, "Die Einstufung ist schon erledigt.") from ex
    except placement.NotPlaced as ex:
        raise HttpError(409, "Erst den Schnelldurchlauf machen.") from ex
