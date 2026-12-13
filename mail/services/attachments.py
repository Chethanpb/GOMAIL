from django.core.exceptions import ValidationError
from django.db.models import Q

from mail.models import Attachment

MAX_FILES = 5
MAX_BYTES = 10 * 1024 * 1024


def visible_attachments(user):
    draft = Q(message__sender=user, message__sent_at__isnull=True)
    delivered = Q(message__copies__owner=user)
    return Attachment.objects.filter(draft | delivered)


def update_attachments(draft, uploads, removed_ids):
    if removed_ids:
        draft.attachments.filter(pk__in=removed_ids).delete()
    if not uploads:
        return

    sizes = list(draft.attachments.values_list("size", flat=True))
    for upload in uploads:
        if not upload.size:
            raise ValidationError("Attachments cannot be empty.")
        if len(upload.name) > 180:
            raise ValidationError("Use filenames of 180 characters or fewer.")
        sizes.append(upload.size)

    if len(sizes) > MAX_FILES or sum(sizes) > MAX_BYTES:
        raise ValidationError("Attach up to 5 files, with a combined size of 10 MB.")

    for upload in uploads:
        draft.attachments.create(name=upload.name, size=upload.size, data=upload.read())


def copy_attachments(original, draft):
    for attachment in original.attachments.all():
        draft.attachments.create(
            name=attachment.name,
            size=attachment.size,
            data=attachment.data,
        )
