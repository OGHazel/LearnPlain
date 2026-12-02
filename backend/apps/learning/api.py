from ninja import Router, Schema

from apps.content import services as content

from . import services

router = Router(tags=["learning"])


class ReviewIn(Schema):
    item_kind: str = "word"
    item_id: str
    grade: int


@router.get("/due")
def due(request, limit: int = 20):
    ids = services.due_ids(request.user, "word", limit=limit)
    words = content.words()
    return [{"id": i, "es": words[i]["es"], "de": words[i]["de"]} for i in ids if i in words]


@router.post("/review")
def review(request, data: ReviewIn):
    st = services.record(request.user, data.item_kind, data.item_id, data.grade)
    return {"item_id": st.item_id, "due": st.due, "interval": st.interval}
