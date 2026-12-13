from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from .models import User


class AccountTests(TestCase):
    def setUp(self):
        self.registration = {
            "username": "Alex.1999",
            "display_name": "Alex Paul",
            "password1": "Meadow-Quartz-4938",
            "password2": "Meadow-Quartz-4938",
        }

    def test_signup_then_sign_in_by_full_address(self):
        response = self.client.post(reverse("accounts:register"), self.registration)
        self.assertRedirects(response, reverse("mail:inbox"))
        user = User.objects.get()
        self.assertEqual(user.address, f"alex.1999@{settings.MAIL_DOMAIN}")
        self.assertTrue(user.check_password(self.registration["password1"]))

        self.client.post(reverse("accounts:logout"))
        response = self.client.post(reverse("accounts:login"), {
            "username": user.address.upper(),
            "password": self.registration["password1"],
        })
        self.assertRedirects(response, reverse("mail:inbox"))

    def test_duplicate_case_and_invalid_username_are_rejected(self):
        User.objects.create_user("alex.1999")
        for username in ("Alex.1999", "abc@def", "abc..def", "aa"):
            self.registration["username"] = username
            response = self.client.post(reverse("accounts:register"), self.registration)
            self.assertIn("username", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_profile_and_password_screens(self):
        user = User.objects.create_user("maya")
        self.client.force_login(user)
        for name in ("profile", "password"):
            self.assertEqual(self.client.get(reverse("accounts:" + name)).status_code, 200)
        response = self.client.post(reverse("accounts:profile"), {
            "display_name": "Maya S", "signature": "Regards, Maya",
        })
        self.assertRedirects(response, reverse("mail:inbox"))
        self.assertContains(self.client.get(reverse("mail:compose")), "Regards, Maya")

    def test_mailbox_needs_sign_in(self):
        for name in ("mail:inbox", "mail:compose", "accounts:profile"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, reverse("accounts:login") + "?next=" + reverse(name))
