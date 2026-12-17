from ninja import Router

from apps.content.services import catalog

from ..schemas import DueWordOut, ReviewIn, ReviewOut
from ..services import reviews

router = Router(tags=["learning"])


@router.get("/due", response=list[DueWordOut])
def due(request, limit: int = 20):
    words = catalog.words()
    return [
        {"id": i, "es": words[i]["es"], "de": words[i]["de"]}
        for i in reviews.due_ids(request.user, "word", limit=limit)
        if i in words
    ]


@router.post("/review", response=ReviewOut)
def review(request, data: ReviewIn):
    return reviews.record(request.user, data.item_kind, data.item_id, data.grade)
