"""Formate für Wiederholungen aus den Spielen."""
from datetime import datetime

from ninja import Schema


class ReviewIn(Schema):
    item_kind: str = "word"
    item_id: str
    grade: int


class ReviewOut(Schema):
    item_id: str
    due: datetime
    interval: float


class DueWordOut(Schema):
    id: str
    es: str
    de: list[str]

