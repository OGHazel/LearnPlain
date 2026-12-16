from ninja import Router
from ninja.errors import HttpError

from ..schemas import CsrfOut, LinkCheckOut, LoginIn, MeOut, OkOut, SetPasswordIn, TokenIn, UserOut
from ..services import session

router = Router(tags=["auth"])


@router.get("/csrf", auth=None, response=CsrfOut)
def csrf(request):
    return {"csrftoken": session.csrf_token(request)}


@router.post("/login", auth=None, response=UserOut)
def login(request, data: LoginIn):
    try:
        return session.sign_in(request, data.username, data.password)
    except session.TooManyAttempts as ex:
        raise HttpError(429, str(ex)) from ex
    except session.AuthError as ex:
        raise HttpError(401, str(ex)) from ex


@router.post("/logout", response=OkOut)
def logout(request):
    session.sign_out(request)
    return {"ok": True}


@router.get("/me", response=MeOut)
def me(request):
    return session.me(request.user)


@router.post("/check-token", auth=None, response=LinkCheckOut)
def check_token(request, data: TokenIn):
    return session.check_link(data.uid, data.token)


@router.post("/set-password", auth=None, response=UserOut)
def set_password(request, data: SetPasswordIn):
    try:
        return session.set_password(request, data.uid, data.token, data.password)
    except session.AuthError as ex:
        raise HttpError(400, str(ex)) from ex
