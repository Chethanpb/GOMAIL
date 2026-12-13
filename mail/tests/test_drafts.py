import uuid

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from mail.models import Attachment, Message
from .base import MailTestCase


class DraftTests(MailTestCase):
    def test_autosave_edit_and_send(self):
        draft_id = str(uuid.uuid4())
        response = self.compose(draft_id=draft_id, action="autosave", to="incomplete@")
        self.assertEqual(response.json()["version"], 1)
        self.assertContains(self.client.get(response.json()["url"]), "incomplete@")
        self.assertFalse(self.maya.mailbox.exists())
        response = self.compose(draft_id=draft_id, version=1, to="maya")
        self.assertRedirects(response, "/")
        self.assertEqual(self.maya.mailbox.get().message.to, self.maya.address)
        self.assertEqual(Message.objects.count(), 1)

    def test_stale_draft_is_rejected(self):
        draft = Message.objects.create(sender=self.alex)
        self.compose(draft_id=draft.pk, version=1, body="Newest", action="save")
        response = self.compose(draft_id=draft.pk, version=1, body="Old", action="autosave")
        self.assertEqual(response.status_code, 400)
        draft.refresh_from_db()
        self.assertEqual(draft.body, "Newest")

    def test_other_users_cannot_edit_send_or_discard_my_draft(self):
        draft = Message.objects.create(sender=self.maya)
        edit = reverse("mail:edit", args=[draft.pk])
        discard = reverse("mail:discard", args=[draft.pk])
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.compose(draft_id=draft.pk, version=1).status_code, 404)
        self.assertEqual(self.client.post(discard, {"version": 1}).status_code, 404)
        self.assertTrue(Message.objects.filter(pk=draft.pk, sent_at=None).exists())

    def test_files_are_private_before_and_after_send(self):
        file = SimpleUploadedFile("notes.txt", b"agenda")
        self.compose(action="save", files=[file])
        draft = Message.objects.get()
        link = reverse("mail:download", args=[draft.attachments.get().pk])
        self.client.force_login(self.maya)
        self.assertEqual(self.client.get(link).status_code, 404)
        self.client.force_login(self.alex)
        self.compose(draft_id=draft.pk, version=1)
        self.client.force_login(self.sam)
        self.assertEqual(self.client.get(link).status_code, 404)
        self.client.force_login(self.maya)
        response = self.client.get(link)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), b"agenda")

    def test_invalid_recipient_then_retry_retains_one_attachment(self):
        file = SimpleUploadedFile("notes.txt", b"agenda")
        response = self.compose(to="absent", files=[file])
        self.assertContains(response, "notes.txt")
        draft = Message.objects.get()
        self.compose(draft_id=draft.pk, version=draft.version)
        self.assertEqual(self.maya.mailbox.get().message.attachments.count(), 1)

    def test_attachment_limits_roll_back_the_write(self):
        files = []
        for number in range(6):
            files.append(SimpleUploadedFile(f"file-{number}.txt", b"test"))
        self.assertContains(self.compose(files=files), "Attach up to 5 files")
        self.assertFalse(Attachment.objects.exists())
        self.assertFalse(Message.objects.exists())

    def test_forward_clones_file_without_bcc_or_thread(self):
        original = self.send(bcc="sams")
        original.attachments.create(name="report.txt", size=4, data=b"data")
        self.client.force_login(self.maya)
        item = self.maya.mailbox.get()
        url = reverse("mail:respond", args=[item.pk, "forward"])
        self.assertNotContains(self.client.get(url), self.sam.address)
        self.compose(source=item.pk, mode="forward", to="sams")
        forwarded = Message.objects.get(sender=self.maya)
        self.assertNotEqual(forwarded.thread_id, original.thread_id)
        self.assertEqual(forwarded.attachments.get().data, b"data")
