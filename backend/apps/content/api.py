from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from . import services
from .models import Cluster

router = Router(tags=["content"])


@router.get("/clusters")
def list_clusters(request):
    return services.clusters()


@router.get("/clusters/{cid}")
def get_cluster(request, cid: str):
    get_object_or_404(Cluster, id=cid)
    return services.cluster(cid)


@router.get("/words/{wid}")
def get_word(request, wid: str):
    w = services.words().get(wid)
    if not w:
        raise HttpError(404, "Wort nicht gefunden")
    return w
