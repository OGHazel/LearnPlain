"""Controller-Schicht des Lernmoduls."""
from ninja import Router

from .learn import router as learn
from .reviews import router as reviews
from .sessions import router as sessions

router = Router()
router.add_router("", reviews)
router.add_router("", learn)
router.add_router("", sessions)

__all__ = ["router"]
