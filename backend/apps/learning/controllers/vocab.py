"""Vokabelheft: eigene Wörter mit Gedächtnisstand."""

from ninja import Query, Router
from ninja.errors import HttpError

from ..schemas import TapIn, WordsIn
from ..services import decks, garden, seen, verb_forms, vocab, wordcard

router = Router(tags=["learning"])


@router.get("/vocab")
def notebook(
    request, wt: str | None = Query(None, max_length=8), q: str | None = Query(None, min_length=2, max_length=60)
):
    return vocab.notebook(request.user, wt=wt, q=q)


@router.post("/vocab")
def remember(request, data: WordsIn):
    """Ausgesuchte Wörter ins Heft, ab morgen in der Wiederholung."""
    try:
        return seen.remember(request.user, data.words)
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex


@router.get("/discover")
def discover(
    request,
    level: str = Query("", max_length=2),
    cluster: str = Query("", max_length=16),
    wt: str = Query("", max_length=8),
    q: str = Query("", max_length=60),
    new: bool = False,
    offset: int = Query(0, ge=0, le=100_000),
):
    """Alle Wörter des Kurses zum Stöbern, seitenweise."""
    return vocab.discover(request.user, level=level, cluster=cluster, wt=wt, q=q, new=new, offset=offset)


@router.get("/forms")
def forms(request):
    """Formen-Trainer: Zeiten mit Stufen und fälligen Formen."""
    return verb_forms.overview(request.user)


@router.get("/decks")
def list_decks(request):
    """Lernstapel mit Stufen und fälligen Karten; Admins sehen auch, was der Import übersprungen hat."""
    return decks.overview(request.user)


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
