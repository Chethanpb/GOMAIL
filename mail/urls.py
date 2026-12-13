from django.urls import path

from .views import compose, mailbox

app_name = "mail"
urlpatterns = [
    path("", mailbox.inbox, name="inbox"),
    path("mail/action/", mailbox.action, name="action"),
    path("labels/new/", mailbox.create_label, name="create-label"),
    path("labels/<int:label_id>/delete/", mailbox.delete_label, name="delete-label"),
    path("files/<int:file_id>/", mailbox.download, name="download"),
    path("compose/", compose.compose, name="compose"),
    path("compose/<int:source_id>/<slug:mode>/", compose.compose, name="respond"),
    path("compose/submit/", compose.submit, name="submit"),
    path("drafts/<uuid:draft_id>/", compose.edit, name="edit"),
    path("drafts/<uuid:draft_id>/discard/", compose.discard, name="discard"),
]
