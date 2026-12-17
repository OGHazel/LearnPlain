"""Controller-Schicht des Lernmoduls."""

from ninja import Router

from .learn import router as learn
from .practice import router as practice
from .reviews import router as reviews
from .scenarios import router as scenarios
from .sessions import router as sessions
from .vocab import router as vocab

router = Router()
router.add_router("", reviews)
router.add_router("", learn)
router.add_router("", sessions)
router.add_router("", vocab)
router.add_router("", scenarios)
router.add_router("", practice)

__all__ = ["router"]
