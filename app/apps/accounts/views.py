"""Login and logout pages."""

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy


class TadweenLoginView(LoginView):
    """Session login for the browser UI."""

    template_name = "registration/login.html"
    redirect_authenticated_user = True


class TadweenLogoutView(LogoutView):
    """End the session and return to the login page."""

    next_page = reverse_lazy("login")
