from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from mail.models import MailboxItem, Message
from mail.ml.predict import classify
from .recipients import resolve_recipients


@transaction.atomic
def deliver(draft, sender):
    """Publish all mailbox copies in one transaction, only once per draft."""
    message = Message.objects.select_for_update().get(pk=draft.pk, sender=sender)
    if message.sent_at or draft.version != message.version:
        raise ValidationError("This draft changed or was already sent. Reload your mailbox.")

    recipients = resolve_recipients(message)
    message.sent_at = timezone.now()
    message.save()

    sent_copy = MailboxItem(
        message=message,
        owner=sender,
        role=MailboxItem.Role.AUTHOR,
        folder=MailboxItem.Folder.SENT,
        received_at=message.sent_at,
        is_read=True,
    )
    copies = [sent_copy]
    classification = classify(message.subject, message.body)
    for user in recipients:
        copy = MailboxItem(
            message=message,
            owner=user,
            role=MailboxItem.Role.RECIPIENT,
            folder=MailboxItem.Folder.INBOX,
            **classification,
            received_at=message.sent_at,
        )
        copies.append(copy)
    MailboxItem.objects.bulk_create(copies)
    return message
