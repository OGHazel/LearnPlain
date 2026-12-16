"""Einstufung und Tagesplan."""
from ninja import Router
from ninja.errors import HttpError

from ..schemas import PlacementIn, PlacementOut, PlacementQuestionOut
from ..services import placement, planner

router = Router(tags=["learning"])


@router.get("/today")
def today(request):
    return planner.today(request.user)


@router.get("/lessons")
def lessons(request):
    return planner.lessons_with_status(request.user)


@router.get("/placement", response=list[PlacementQuestionOut])
def placement_questions(request):
    return placement.questions()


@router.post("/placement", response=PlacementOut)
def place(request, data: PlacementIn):
    try:
        return placement.place(request.user, data.answers)
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex
    except placement.AlreadyPlaced as ex:
        raise HttpError(409, "Die Einstufung ist schon erledigt.") from ex
