"""Formate für Einstufung, Tagesplan und Sitzungen."""

from typing import Annotated, Literal

from pydantic import Field
from ninja import Schema


class PlacementQuestionOut(Schema):
    id: str
    s: str
    o: list[str]


class PlacementIn(Schema):
    mode: Literal["quick", "open"] = "quick"
    answers: dict[Annotated[str, Field(max_length=16)], int | None] = Field(max_length=200)


class PlacementNextOut(Schema):
    question: PlacementQuestionOut | None  # None: fertig, Antworten jetzt abschicken
    lesson: int = 0
    lessons: int = 0
    number: int = 0
    per_lesson: int = 0


class PlacementOut(Schema):
    recognized: list[str]
    start: str | None


WordId = Annotated[str, Field(min_length=1, max_length=80)]


class WordsIn(Schema):
    words: list[WordId] = Field(min_length=1, max_length=20)


class TapIn(Schema):
    form: str = Field(min_length=1, max_length=40)


class AnswerIn(Schema):
    index: int
    answer: dict = {}


class StartIn(Schema):
    kind: Literal[
        "daily", "scenario", "prep", "repair", "pick", "words", "rule", "relearn", "learn", "forms", "deck"
    ] = "daily"
    lesson: str = Field(default="", max_length=16)  # pick: offene Lektion; rule, relearn: gelernte
    scenario: str = Field(default="", max_length=24)
    code: str = Field(default="", max_length=8)  # repair: Fehlercode; forms: Zeit, leer = alles Fällige
    words: list[WordId] = Field(default=[], max_length=20)  # learn: ausgesuchte Wörter
    deck: str = Field(default="", max_length=40)
    scope: Literal["mine", "all"] = "mine"  # forms: eigene Verben oder alle
    speak: bool = False  # Mikrofon an: Sprech-Aufgaben; aus: Diktat statt Nachsprechen


class SpeedIn(Schema):
    answers: list[int | None] = Field(max_length=60)
