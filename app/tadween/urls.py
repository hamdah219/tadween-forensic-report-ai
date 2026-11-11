"""URL routes for web."""

from django.urls import path

from tadween.health import health

urlpatterns = [
    path("health", health, name="health"),
]
