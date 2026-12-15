from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    display_name = models.CharField(max_length=80, blank=True)
    signature = models.CharField(max_length=300, blank=True)

    @property
    def is_sample_sender(self):
        return not self.is_active and self.username.endswith(".example") and "@" in self.username

    @property
    def address(self):
        if self.is_sample_sender:
            return self.username
        return f"{self.username}@{settings.MAIL_DOMAIN}"

    @property
    def name(self):
        return self.display_name or self.username

    @property
    def initials(self):
        parts = self.name.split()
        if len(parts) < 2:
            return self.name[:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def color(self):
        return self.pk % 6
