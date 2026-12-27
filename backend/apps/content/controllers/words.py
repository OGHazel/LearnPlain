from ninja import Query, Router
from ninja.errors import HttpError

from ..schemas import AudioOut, LookupOut, WordOut
from ..services import audio, catalog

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


# Längste Lesetext-Zeile hat gut 2.500 Zeichen; test_spanish prüft, dass jeder gerenderte Satz darunter bleibt
AUDIO_TEXT_MAX = 3000


@router.get("/audio", response=AudioOut)
def audio_for_text(request, text: str = Query(..., min_length=1, max_length=AUDIO_TEXT_MAX)):
    """Gerenderter Clip zu einem Text, sonst url None (dann liest der Browser vor)."""
    return {"url": audio.url_for_text(text)}


@router.get("/lookup", response=LookupOut)
def lookup(request, form: str = Query(..., min_length=1, max_length=40)):
    """Wort antippen: Bedeutungen genau dieser Form und ihre Aussprache (Clip, falls gerendert)."""
    f = form.strip().lower()
    return {"form": f, "audio": audio.url_for_text(f), "entries": catalog.lookup(f)}
