"""Controller-Schicht: nimmt HTTP-Anfragen an, ruft Services auf, gibt Schemas zurück.
Kein Datenbankzugriff hier."""

from ninja import Router

from .clusters import router as clusters_router
from .words import router as words_router

router = Router(tags=["content"])
router.add_router("", clusters_router)
router.add_router("", words_router)
