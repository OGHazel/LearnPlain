"""Controller-Schicht des Fortschrittsmoduls."""
from ninja import Router

from ..schemas import SummaryOut
from ..services import summary as summary_service

router = Router(tags=["progress"])


@router.get("/summary", response=SummaryOut)
def summary(request):
    return summary_service.summary(request.user)
