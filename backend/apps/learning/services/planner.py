"""Tagesplan: was heute dran ist."""
from . import placement


def today(user) -> dict:
    if not placement.is_placed(user):
        return {"needs_placement": True}
    return {"needs_placement": False}
