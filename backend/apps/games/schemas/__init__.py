"""Ein- und Ausgabeformate der Spiel-API."""
from typing import Any

from ninja import Schema
from pydantic import Field


class AttemptIn(Schema):
    item_id: str = Field(max_length=80)
    correct: bool
    answer: str = Field("", max_length=2000)     # gespeichert werden die ersten 300 Zeichen
    ms: int = Field(0, ge=0, le=3_600_000)


class FinishIn(Schema):
    attempts: list[AttemptIn] = Field(max_length=200)
    duration_ms: int = Field(0, ge=0, le=86_400_000)


class RoundOut(Schema):
    session_id: int | None
    game: str
    name: str
    focus: str
    tier: int
    implemented: bool
    params: dict[str, Any]
    items: list[dict[str, Any]]   # Aufbau je Spiel siehe services/round_builder.py


class FinishOut(Schema):
    correct: int
    total: int
    best: int
    wrong: list[str]
