from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.urls import path, reverse_lazy

from . import views
from .forms import LoginForm

app_name = "accounts"

sign_in = LoginView.as_view(
    template_name="accounts/login.html",
    authentication_form=LoginForm,
    redirect_authenticated_user=True,
)
change_password = PasswordChangeView.as_view(
    template_name="accounts/password.html",
    success_url=reverse_lazy("accounts:profile", query={"changed": 1}),
)

urlpatterns = [
    path("login/", sign_in, name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    path("password/", change_password, name="password"),
]
