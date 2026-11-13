"""URL routes for web."""

from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path
from django_prometheus import exports

from apps.accounts.views import TadweenLoginView, TadweenLogoutView
from apps.approval.views import approve_action
from apps.cases.views import case_detail, case_list
from apps.findings.views import findings_edit
from apps.review.views import review_page
from tadween.health import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
    path(
        "metrics",
        login_not_required(exports.ExportToDjangoView),
        name="prometheus-django-metrics",
    ),
    path("login/", TadweenLoginView.as_view(), name="login"),
    path("logout/", TadweenLogoutView.as_view(), name="logout"),
    path("cases/", case_list, name="case_list"),
    path("cases/<uuid:case_id>/", case_detail, name="case_detail"),
    path("cases/<uuid:case_id>/findings/", findings_edit, name="findings_edit"),
    path("cases/<uuid:case_id>/review/", review_page, name="review_page"),
    path(
        "report-versions/<int:version_id>/approve-action/",
        approve_action,
        name="approve_action",
    ),
    path("api/v1/", include("apps.api.urls")),
]
