import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from mail.models import Message
from .attachments import copy_attachments, update_attachments
from .recipients import parse_addresses

EDITABLE_FIELDS = ("to", "cc", "bcc", "subject", "body")


def drafts_for(user):
    return Message.objects.filter(sender=user, sent_at__isnull=True)


def edit_values(draft):
    values = {"draft_id": draft.pk, "version": draft.version}
    for field in EDITABLE_FIELDS:
        values[field] = getattr(draft, field)
    return values


def reply_addresses(message, user, include_all):
    addresses = [message.sender.address]
    if include_all or message.sender_id == user.pk:
        addresses.extend(parse_addresses(message.to))
    if include_all:
        addresses.extend(parse_addresses(message.cc))

    others = []
    for address in addresses:
        if address != user.address and address not in others:
            others.append(address)
    if not others:
        return user.address
    return ", ".join(others)


def new_values(user, source=None, mode=""):
    values = {"draft_id": uuid.uuid4(), "version": 0, "body": ""}
    if user.signature:
        values["body"] = f"\n\n{user.signature}"
    if source is None:
        return values

    original = source.message
    values["mode"] = mode
    values["source"] = source.pk
    if mode == "forward":
        values["subject"] = f"Fwd: {original.subject}"[:200]
        values["body"] += (
            "\n\n---------- Forwarded message ----------\n"
            f"From: {original.sender.name} <{original.sender.address}>\n"
            f"Subject: {original.subject}\n\n{original.body}"
        )
    else:
        values["to"] = reply_addresses(original, user, mode == "reply-all")
        subject = original.subject
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"
        values["subject"] = subject[:200]
    return values


@transaction.atomic
def save_draft(user, values, uploads=(), removed_ids=()):
    """Reject stale browser tabs instead of overwriting a newer edit."""
    original = None
    is_new = values["version"] == 0
    if is_new:
        draft = Message(pk=values["draft_id"], sender=user)
        if values["source"]:
            mailbox = user.mailbox.select_related("message")
            original = get_object_or_404(mailbox, pk=values["source"]).message
            if values["mode"] in ("reply", "reply-all"):
                draft.thread_id = original.thread_id
    else:
        drafts = drafts_for(user).select_for_update()
        draft = get_object_or_404(drafts, pk=values["draft_id"])
        if draft.version != values["version"]:
            raise ValidationError("Another tab changed this draft. Reopen it before editing.")
        draft.version += 1

    for field in EDITABLE_FIELDS:
        setattr(draft, field, values[field])
    draft.save(force_insert=is_new)

    if original and values["mode"] == "forward":
        copy_attachments(original, draft)
    update_attachments(draft, uploads, removed_ids)
    return draft
