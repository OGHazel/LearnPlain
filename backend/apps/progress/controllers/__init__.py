"""Controller-Schicht des Fortschrittsmoduls."""

from ninja import Router

from ..schemas import SummaryOut
from ..services import overview as overview_service
from ..services import summary as summary_service

router = Router(tags=["progress"])


@router.get("/summary", response=SummaryOut)
def summary(request):
    return summary_service.summary(request.user)


@router.get("/overview")
def overview(request):
    return overview_service.overview(request.user)
