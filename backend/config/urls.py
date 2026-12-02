from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from .api import api

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    # Vorgerenderte Audiodateien (lokaler Betrieb, kein eigener Webserver nötig)
    re_path(r"^audio/(?P<path>[0-9a-f]{2}/[0-9a-f]+\.(?:opus|wav))$", serve, {"document_root": settings.AUDIO_DIR}),
]
