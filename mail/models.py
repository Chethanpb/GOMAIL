"""Message content is shared. Folders, stars and labels belong to each mailbox."""

import uuid

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    thread_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    sender = models.ForeignKey(User, on_delete=models.PROTECT, related_name="outgoing")
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    # A draft can contain incomplete addresses. Resolve them only on send.
    to = models.CharField(max_length=2000, blank=True)
    cc = models.CharField(max_length=2000, blank=True)
    bcc = models.CharField(max_length=2000, blank=True)

    class Meta:
        indexes = [models.Index(fields=["sender", "sent_at", "-updated_at"])]

    @property
    def title(self):
        return self.subject or "(No subject)"


class Attachment(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="attachments")
    name = models.CharField(max_length=180)
    size = models.PositiveIntegerField()
    # Small files share the message transaction and deletion lifecycle.
    data = models.BinaryField()

    @property
    def extension(self):
        if "." in self.name:
            return self.name.rsplit(".", 1)[1][:5].upper()
        return "FILE"


class Label(models.Model):
    class Color(models.TextChoices):
        VIOLET = "violet", "Violet"
        BLUE = "blue", "Blue"
        CORAL = "coral", "Coral"
        GREEN = "green", "Green"
        GOLD = "gold", "Gold"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="labels")
    name = models.CharField(max_length=30)
    color = models.CharField(max_length=10, choices=Color, default=Color.VIOLET)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_mailbox_label")
        ]


class MailboxItem(models.Model):
    class Role(models.TextChoices):
        AUTHOR = "author", "Author"
        RECIPIENT = "recipient", "Recipient"

    class Folder(models.TextChoices):
        INBOX = "inbox", "Inbox"
        SENT = "sent", "Sent"
        ARCHIVE = "archive", "Archive"
        TRASH = "trash", "Trash"

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="copies")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mailbox")
    role = models.CharField(choices=Role, max_length=10)
    category = models.CharField(max_length=12, blank=True)
    prediction = models.CharField(max_length=12, blank=True)
    signals = models.JSONField(default=list, blank=True)
    folder = models.CharField(choices=Folder, max_length=10)
    previous_folder = models.CharField(choices=Folder, max_length=10, blank=True)
    is_read = models.BooleanField(default=False)
    is_starred = models.BooleanField(default=False)
    labels = models.ManyToManyField(Label, related_name="items", blank=True)
    received_at = models.DateTimeField()

    class Meta:
        ordering = ["-received_at", "-pk"]
        indexes = [
            models.Index(fields=["owner", "folder", "-received_at"]),
            models.Index(fields=["owner", "is_starred", "-received_at"]),
        ]
        constraints = [
            # Self-addressed mail needs both an Inbox and a Sent copy.
            models.UniqueConstraint(
                fields=["owner", "message", "role"], name="one_copy_per_mailbox_role"
            )
        ]

    @property
    def is_author(self):
        return self.role == self.Role.AUTHOR
