"""Ein- und Ausgabeformate der Konten-API."""

from ninja import Schema


class LoginIn(Schema):
    username: str
    password: str


class TokenIn(Schema):
    uid: str
    token: str


class SetPasswordIn(TokenIn):
    password: str


class UserOut(Schema):
    username: str


class MeOut(UserOut):
    is_staff: bool


class LinkCheckOut(Schema):
    valid: bool
    username: str | None


class CsrfOut(Schema):
    csrftoken: str


class OkOut(Schema):
    ok: bool
