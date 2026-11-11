"""URL routes for web."""

from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import TadweenLoginView, TadweenLogoutView
from apps.cases.views import case_detail, case_list
from apps.findings.views import findings_edit
from tadween.health import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
    path("login/", TadweenLoginView.as_view(), name="login"),
    path("logout/", TadweenLogoutView.as_view(), name="logout"),
    path("cases/", case_list, name="case_list"),
    path("cases/<uuid:case_id>/", case_detail, name="case_detail"),
    path("cases/<uuid:case_id>/findings/", findings_edit, name="findings_edit"),
    path("api/v1/", include("apps.api.urls")),
]
