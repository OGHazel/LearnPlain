"""Formate für Wiederholungen aus den Spielen."""
from datetime import datetime
from typing import Literal

from ninja import Schema
from pydantic import Field


class ReviewIn(Schema):
    item_kind: Literal["word", "sentence"] = "word"
    item_id: str = Field(max_length=80)
    grade: int = Field(ge=0, le=3)        # 0 falsch, 1 schwer, 2 gut, 3 leicht


class ReviewOut(Schema):
    item_id: str
    due: datetime
    interval: float


class DueWordOut(Schema):
    id: str
    es: str
    de: list[str]

