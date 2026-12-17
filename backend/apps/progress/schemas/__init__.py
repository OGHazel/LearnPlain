"""Ausgabeformate der Fortschritts-API."""

from ninja import Schema


class ClusterProgressOut(Schema):
    id: str
    words: int
    seen: int
    mastered: int
    rounds: int


class SummaryOut(Schema):
    due: int
    clusters: list[ClusterProgressOut]
