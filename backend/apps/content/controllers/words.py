from ninja import Query, Router
from ninja.errors import HttpError

from ..schemas import WordOut
from ..services import catalog

router = Router()


@router.get("/words", response=list[WordOut])
def search_words(request, q: str = Query(..., min_length=2, max_length=60)):
    """Suche nach Grundform oder einer beliebigen Form (tengo -> tener, mesas -> la mesa)."""
    words = catalog.words()
    return [words[i] for i in catalog.search(q)]


@router.get("/words/{wid}", response=WordOut)
def get_word(request, wid: str):
    w = catalog.words().get(wid)
    if not w:
        raise HttpError(404, "Wort nicht gefunden")
    return w
