"""Vokabelheft: eigene Wörter mit Gedächtnisstand."""

from ninja import Query, Router

from ..services import vocab

router = Router(tags=["learning"])


@router.get("/vocab")
def notebook(
    request, wt: str | None = Query(None, max_length=8), q: str | None = Query(None, min_length=2, max_length=60)
):
    return vocab.notebook(request.user, wt=wt, q=q)
