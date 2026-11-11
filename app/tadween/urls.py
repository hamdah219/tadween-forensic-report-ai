"""URL routes for web."""

from django.contrib import admin
from django.urls import path

from tadween.health import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
]
