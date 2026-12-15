"""Owner-scoped queries for the folders, search results and reading pane."""

from django.conf import settings
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import Attachment, MailboxItem
from .ml.text import CATEGORIES
from .services.compose import drafts_for

Folder = MailboxItem.Folder
FOLDERS = {
    "inbox": "Inbox",
    **{category: category.title() for category in CATEGORIES},
    "starred": "Starred",
    "sent": "Sent",
    "drafts": "Drafts",
    "archive": "Archive",
    "all": "All mail",
    "trash": "Trash",
    "label": "Label",
}


def navigation(user):
    return {
        "categories": CATEGORIES,
        "unread": user.mailbox.filter(folder=Folder.INBOX, is_read=False).count(),
        "draft_count": drafts_for(user).count(),
        "labels": user.labels.all(),
    }


def search_mail(items, term):
    sender = term.removesuffix(f"@{settings.MAIL_DOMAIN}") or term
    match = (
        Q(message__subject__icontains=term)
        | Q(message__body__icontains=term)
        | Q(message__sender__username__icontains=sender)
        | Q(message__sender__display_name__icontains=term)
        | Q(message__to__icontains=term)
        | Q(message__cc__icontains=term)
    )
    # Recipients must not be able to discover a blind copy by searching for it.
    author = Q(role=MailboxItem.Role.AUTHOR)
    return items.filter(match | (author & Q(message__bcc__icontains=term)))


def folder_items(user, folder, label, term, kind):
    if folder == "drafts":
        drafts = drafts_for(user)
        if term:
            drafts = drafts.filter(
                Q(subject__icontains=term) | Q(body__icontains=term) | Q(to__icontains=term)
            )
        return drafts.order_by("-updated_at")

    items = user.mailbox.select_related("message__sender").prefetch_related("labels")
    if folder in CATEGORIES:
        items = items.filter(folder=Folder.INBOX, category=folder)
    elif folder in Folder.values:
        items = items.filter(folder=folder)
    else:
        items = items.exclude(folder=Folder.TRASH)
        if folder == "starred":
            items = items.filter(is_starred=True)
        elif folder == "label":
            items = items.filter(labels=label)
        elif folder != "all":
            raise Http404

    if term:
        items = search_mail(items, term)
    files = Attachment.objects.filter(message_id=OuterRef("message_id"))
    items = items.annotate(has_files=Exists(files))
    if kind == "unread":
        items = items.filter(is_read=False)
    elif kind == "files":
        items = items.filter(has_files=True)
    return items


def reading_pane(user, item_id):
    files = Prefetch("message__attachments", queryset=Attachment.objects.defer("data"))
    mailbox = user.mailbox.select_related("message__sender").prefetch_related(files, "labels")
    selected = get_object_or_404(mailbox, pk=item_id)
    if not selected.is_read:
        selected.is_read = True
        selected.save(update_fields=["is_read"])

    # A thread ID is only a grouping key. It never grants access to a message.
    earlier = user.mailbox.filter(message__thread_id=selected.message.thread_id)
    earlier = earlier.exclude(message_id=selected.message_id).exclude(folder=Folder.TRASH)
    earlier = earlier.select_related("message__sender").order_by("-received_at")[:30]
    return selected, earlier
