"""Formate für Einstufung, Tagesplan und Sitzungen."""
from ninja import Schema


class PlacementQuestionOut(Schema):
    s: str
    o: list[str]


class PlacementIn(Schema):
    answers: list[int | None]


class PlacementOut(Schema):
    start: str | None
    skipped: list[str]


class AnswerIn(Schema):
    index: int
    answer: dict = {}
