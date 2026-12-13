from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from mail.forms import ComposeForm
from mail.models import Message
from mail.queries import navigation
from mail.services.compose import drafts_for, edit_values, new_values, save_draft
from mail.services.delivery import deliver
from .mailbox import positive_id


def show_editor(request, form, draft=None, forwarding=False):
    context = navigation(request.user)
    context["form"] = form
    context["draft"] = draft
    context["forwarding"] = forwarding
    if draft:
        context["files"] = draft.attachments.defer("data")
    return render(request, "mail/compose.html", context)


@login_required
@require_GET
def compose(request, source_id=None, mode=None):
    source = None
    if source_id:
        if mode not in ("reply", "reply-all", "forward"):
            raise Http404
        mailbox = request.user.mailbox.select_related("message__sender")
        source = get_object_or_404(mailbox, pk=source_id)
    values = new_values(request.user, source, mode)
    form = ComposeForm(initial=values)
    return show_editor(request, form, forwarding=mode == "forward")


@login_required
@require_GET
def edit(request, draft_id):
    draft = get_object_or_404(drafts_for(request.user), pk=draft_id)
    return show_editor(request, ComposeForm(initial=edit_values(draft)), draft)


def report_problem(request, form, autosave, draft=None):
    if autosave:
        return JsonResponse({"errors": form.errors}, status=400)
    if draft is None and form.cleaned_data.get("draft_id"):
        draft = drafts_for(request.user).filter(pk=form.cleaned_data["draft_id"]).first()
    return show_editor(request, form, draft)


@login_required
@require_POST
def submit(request):
    action = request.POST.get("action")
    if action not in ("save", "autosave", "send"):
        return HttpResponseBadRequest("Unknown compose action.")

    autosave = action == "autosave"
    form = ComposeForm(request.POST)
    if not form.is_valid():
        return report_problem(request, form, autosave)

    removed = [positive_id(value) for value in request.POST.getlist("remove")]
    uploads = request.FILES.getlist("files")
    try:
        draft = save_draft(request.user, form.cleaned_data, uploads, removed)
    except IntegrityError:
        form.add_error(None, "This draft was already saved. Reopen it from Drafts.")
        return report_problem(request, form, autosave)
    except ValidationError as error:
        form.add_error(None, error)
        return report_problem(request, form, autosave)

    if autosave:
        return JsonResponse({
            "version": draft.version,
            "url": reverse("mail:edit", args=[draft.pk]),
        })
    if action == "save":
        messages.success(request, "Draft saved.")
        return redirect(reverse("mail:inbox") + "?folder=drafts")

    # Save before delivery so a bad recipient never loses the text or files.
    try:
        deliver(draft, request.user)
    except ValidationError as error:
        form = ComposeForm(data=edit_values(draft))
        form.is_valid()
        form.add_error(None, error)
        return report_problem(request, form, False, draft)
    except Message.DoesNotExist:
        raise Http404

    messages.success(request, "Message sent.")
    return redirect("mail:inbox")


@login_required
@require_POST
@transaction.atomic
def discard(request, draft_id):
    drafts = drafts_for(request.user).select_for_update()
    draft = get_object_or_404(drafts, pk=draft_id)
    if request.POST.get("version") != str(draft.version):
        messages.error(request, "A newer draft exists. Check it before discarding.")
    else:
        draft.delete()
        messages.success(request, "Draft discarded.")
    return redirect(reverse("mail:inbox") + "?folder=drafts")
