from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404

from mail.models import MailboxItem, Message
from mail.ml.text import CATEGORIES

Folder = MailboxItem.Folder


def delete_permanently(items):
    trashed = items.filter(folder=Folder.TRASH)
    ids = list(trashed.values_list("message_id", flat=True))
    # A message and its files live until the last owner removes their copy.
    messages = Message.objects.select_for_update().filter(pk__in=ids)
    locked_ids = list(messages.values_list("pk", flat=True))
    trashed.delete()
    Message.objects.filter(pk__in=locked_ids, copies__isnull=True).delete()


@transaction.atomic
def apply_action(user, item_ids, action, label_id=None):
    items = user.mailbox.filter(pk__in=item_ids)
    if not items.exists():
        raise ValidationError("Select at least one message.")

    if action.startswith("category:") and action[9:] in CATEGORIES:
        items.filter(role=MailboxItem.Role.RECIPIENT).update(category=action[9:])
    elif action == "read":
        items.update(is_read=True)
    elif action == "unread":
        items.update(is_read=False)
    elif action == "star":
        items.update(is_starred=True)
    elif action == "unstar":
        items.update(is_starred=False)
    elif action == "archive":
        items.filter(folder=Folder.INBOX).update(folder=Folder.ARCHIVE)
    elif action == "unarchive":
        items.filter(folder=Folder.ARCHIVE).update(folder=Folder.INBOX)
    elif action == "trash":
        items.exclude(folder=Folder.TRASH).update(previous_folder=F("folder"), folder=Folder.TRASH)
    elif action == "restore":
        items.filter(folder=Folder.TRASH).update(folder=F("previous_folder"), previous_folder="")
    elif action == "delete":
        delete_permanently(items)
    elif action in ("label", "unlabel"):
        label = get_object_or_404(user.labels, pk=label_id)
        if action == "label":
            label.items.add(*items)
        else:
            label.items.remove(*items)
    else:
        raise ValidationError("Unknown mailbox action.")
