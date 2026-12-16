"""Controller-Schicht des Lernmoduls."""
from ninja import Router

from .learn import router as learn
from .reviews import router as reviews

router = Router()
router.add_router("", reviews)
router.add_router("", learn)

__all__ = ["router"]
