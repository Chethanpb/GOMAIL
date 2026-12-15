from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.http import FileResponse, Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from mail.forms import LabelForm
from mail.queries import FOLDERS, folder_items, navigation, reading_pane
from mail.services.actions import apply_action
from mail.services.attachments import visible_attachments


def positive_id(value):
    if not value or not value.isdecimal() or len(value) > 18:
        raise Http404
    return int(value)


@login_required
@require_GET
def inbox(request):
    user = request.user
    folder = request.GET.get("folder", "inbox")
    if folder not in FOLDERS:
        raise Http404
    term = request.GET.get("q", "").strip()[:150]
    kind = request.GET.get("filter", "")
    title = FOLDERS[folder]
    label = None
    if folder == "label":
        label_id = positive_id(request.GET.get("label"))
        label = get_object_or_404(user.labels, pk=label_id)
        title = label.name

    selected = None
    conversation = []
    if request.GET.get("open") and folder != "drafts":
        item_id = positive_id(request.GET["open"])
        selected, conversation = reading_pane(user, item_id)

    items = folder_items(user, folder, label, term, kind)
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    context = navigation(user)
    context.update({
        "folder": folder,
        "title": title,
        "active_label": label,
        "term": term,
        "kind": kind,
        "page": page,
        "selected": selected,
        "conversation": conversation,
        "label_form": LabelForm(),
    })
    return render(request, "mail/inbox.html", context)


@login_required
@require_POST
def action(request):
    ids = request.POST.getlist("items")
    if len(ids) > 25:
        return HttpResponseBadRequest("Select up to 25 messages at a time.")
    item_ids = [positive_id(value) for value in ids]
    operation = request.POST.get("action", "")
    label_id = None
    if operation in ("label", "unlabel"):
        label_id = positive_id(request.POST.get("label_id"))

    try:
        apply_action(request.user, item_ids, operation, label_id)
    except ValidationError as error:
        messages.error(request, error.messages[0])

    # Rebuild only a local mailbox URL so no request can redirect off site.
    params = request.GET.copy()
    if operation not in ("star", "unstar", "label", "unlabel"):
        params.pop("open", None)
    return redirect(reverse("mail:inbox") + "?" + params.urlencode())


@login_required
@require_POST
def create_label(request):
    form = LabelForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a color and a label of 1 to 30 characters.")
        return redirect("mail:inbox")

    label = form.save(commit=False)
    label.owner = request.user
    if request.user.labels.filter(name__iexact=label.name).exists():
        messages.error(request, "That label already exists.")
    else:
        try:
            label.save()
        except IntegrityError:
            messages.error(request, "That label already exists.")
        else:
            messages.success(request, "Label created. Open a message to apply it.")
    return redirect("mail:inbox")


@login_required
@require_POST
def delete_label(request, label_id):
    label = get_object_or_404(request.user.labels, pk=label_id)
    label.delete()
    messages.success(request, "Label removed. Your messages are still in their folders.")
    return redirect("mail:inbox")


@login_required
@require_GET
def download(request, file_id):
    # Self-addressed mail can match two copies of the same file.
    attachment = visible_attachments(request.user).filter(pk=file_id).first()
    if attachment is None:
        raise Http404
    return FileResponse(
        BytesIO(attachment.data),
        as_attachment=True,
        filename=attachment.name,
        content_type="application/octet-stream",
    )
