from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from ninja import Router, Schema
from ninja.errors import HttpError

from . import services

router = Router(tags=["auth"])


class TokenIn(Schema):
    uid: str
    token: str


class SetPasswordIn(TokenIn):
    password: str


@router.post("/check-token", auth=None)
def check_token(request, data: TokenIn):
    user = services.user_from_token(data.uid, data.token)
    return {"valid": bool(user), "username": user.username if user else None}


@router.post("/set-password", auth=None)
def set_password(request, data: SetPasswordIn):
    user = services.user_from_token(data.uid, data.token)
    if not user:
        raise HttpError(400, "Der Link ist ungültig oder abgelaufen.")
    try:
        validate_password(data.password, user)
    except ValidationError as ex:
        raise HttpError(400, " ".join(ex.messages)) from ex
    user.set_password(data.password)
    user.save()
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return {"username": user.username}
