from django.urls import include, path

from generation.views import health

urlpatterns = [
    path("health", health),
    path("api/v1/", include("generation.urls")),
]
