from ninja import Router
from ninja.errors import HttpError

from ..schemas import WordOut
from ..services import catalog

router = Router()


@router.get("/words/{wid}", response=WordOut)
def get_word(request, wid: str):
    w = catalog.words().get(wid)
    if not w:
        raise HttpError(404, "Wort nicht gefunden")
    return w
