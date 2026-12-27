"""Vokabelheft: eigene Wörter mit Gedächtnisstand."""

from ninja import Query, Router
from ninja.errors import HttpError

from ..schemas import TapIn
from ..services import garden, seen, vocab, wordcard

router = Router(tags=["learning"])


@router.get("/vocab")
def notebook(
    request, wt: str | None = Query(None, max_length=8), q: str | None = Query(None, min_length=2, max_length=60)
):
    return vocab.notebook(request.user, wt=wt, q=q)


@router.get("/garden")
def word_garden(request):
    """Wortgarten: Stufen, heute fällige Wörter und wie viel Pflege der Wortschatz kostet."""
    return garden.summary(request.user)


@router.get("/vocab/{wid}")
def word_card(request, wid: str):
    """Wortkarte mit allen Formen, auch für Wörter, die noch nicht im Heft stehen."""
    card = wordcard.card(request.user, wid[:80])
    if card is None:
        raise HttpError(404, "Wort nicht gefunden.")
    return card


@router.post("/taps")
def tap(request, data: TapIn):
    """Ein Wort wurde angetippt: als schwaches Wort merken."""
    return seen.tap(request.user, data.form)
