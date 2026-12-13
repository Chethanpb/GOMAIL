from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    username = forms.CharField(max_length=254, label="Username or email")
    error_messages = {
        "invalid_login": "Check your GOMAIL username and password and try again.",
        "inactive": "This account is inactive.",
    }

    def clean_username(self):
        name = self.cleaned_data["username"].lower()
        return name.removesuffix(f"@{settings.MAIL_DOMAIN}")


class RegistrationForm(UserCreationForm):
    username = forms.RegexField(
        regex=r"^[a-zA-Z0-9]+(?:[._-][a-zA-Z0-9]+)*$",
        min_length=3,
        max_length=40,
        error_messages={
            "invalid": "Use letters and numbers separated by dots, dashes or underscores."
        },
    )
    display_name = forms.CharField(max_length=80, label="Full name")

    class Meta:
        model = User
        fields = ["display_name", "username"]

    def clean_username(self):
        username = self.cleaned_data["username"].lower()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That address is taken. Try another username.")
        return username


class ProfileForm(forms.ModelForm):
    display_name = forms.CharField(max_length=80)

    class Meta:
        model = User
        fields = ["display_name", "signature"]
        widgets = {"signature": forms.Textarea(attrs={"rows": 4})}
