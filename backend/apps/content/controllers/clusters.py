from ninja import Router
from ninja.errors import HttpError

from ..schemas import ClusterOut
from ..services import catalog

router = Router()


@router.get("/clusters", response=list[ClusterOut])
def list_clusters(request):
    return catalog.clusters()


@router.get("/clusters/{cid}", response=ClusterOut)
def get_cluster(request, cid: str):
    c = catalog.cluster(cid)
    if not c:
        raise HttpError(404, "Cluster nicht gefunden")
    return c
