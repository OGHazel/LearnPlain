"""Ein- und Ausgabeformate der Spiel-API."""
from typing import Any

from ninja import Schema


class AttemptIn(Schema):
    item_id: str
    correct: bool
    answer: str = ""
    ms: int = 0


class FinishIn(Schema):
    attempts: list[AttemptIn]
    duration_ms: int = 0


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
