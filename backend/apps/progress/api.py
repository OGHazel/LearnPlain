from ninja import Router

from . import services

router = Router(tags=["progress"])


@router.get("/summary")
def summary(request):
    return services.summary(request.user)
