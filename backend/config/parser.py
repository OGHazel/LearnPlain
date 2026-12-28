"""Eingaben der API lesen. Nullzeichen und halbe Unicode-Zeichen kann PostgreSQL nicht speichern: 400 statt 500."""

from typing import Any

from ninja.errors import HttpError
from ninja.parser import Parser


def _storable(value: Any) -> bool:
    if isinstance(value, str):
        return "\0" not in value and not any("\ud800" <= ch <= "\udfff" for ch in value)
    if isinstance(value, dict):
        return all(_storable(k) and _storable(v) for k, v in value.items())
    if isinstance(value, list):
        return all(map(_storable, value))
    return True


def _checked(data):
    if not _storable(data):
        raise HttpError(400, "Unzulässige Zeichen in der Eingabe")
    return data


class SafeTextParser(Parser):
    def parse_body(self, request):
        return _checked(super().parse_body(request))

    def parse_querydict(self, data, list_fields, request):
        return _checked(super().parse_querydict(data, list_fields, request))
