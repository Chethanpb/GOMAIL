from django.core.exceptions import ValidationError
from django.urls import reverse

from mail.models import MailboxItem, Message
from mail.services.delivery import deliver
from .base import MailTestCase


class DeliveryTests(MailTestCase):
    def test_multiple_roles_and_duplicates(self):
        message = self.send(to="MAYA; maya", cc="maya, sams", bcc="sams")
        self.assertEqual(message.to, self.maya.address)
        self.assertEqual(message.cc, self.sam.address)
        self.assertEqual(message.bcc, "")
        self.assertEqual(message.copies.count(), 3)
        self.assertTrue(self.alex.mailbox.get(folder="sent").is_read)
        self.assertFalse(self.maya.mailbox.get(folder="inbox").is_read)

    def test_send_to_self_has_independent_copies(self):
        message = self.send(to="alex")
        self.assertEqual(message.copies.count(), 2)
        self.assertTrue(self.alex.mailbox.get(folder="sent").is_read)
        self.assertFalse(self.alex.mailbox.get(folder="inbox").is_read)

    def test_bad_recipient_keeps_draft_and_sends_to_nobody(self):
        for recipient in ("maya, missing", "maya@example.org", ""):
            response = self.compose(to=recipient)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(Message.objects.filter(sent_at=None).count(), 3)
        self.assertFalse(MailboxItem.objects.exists())

    def test_double_send_does_not_duplicate_copies(self):
        message = self.send()
        with self.assertRaises(ValidationError):
            deliver(message, self.alex)
        self.assertEqual(message.copies.count(), 2)

    def test_bcc_hidden_from_reader_search_and_reply_all(self):
        self.send(bcc="sams")
        sender_copy = self.alex.mailbox.get()
        response = self.client.get("/", {"open": sender_copy.pk, "folder": "sent"})
        self.assertContains(response, self.sam.address)
        self.client.force_login(self.maya)
        item = self.maya.mailbox.get()
        response = self.client.get("/", {"open": item.pk})
        self.assertNotContains(response, self.sam.address)
        results = self.client.get("/", {"q": self.sam.username, "folder": "all"})
        self.assertEqual(results.context["page"].paginator.count, 0)
        url = reverse("mail:respond", args=[item.pk, "reply-all"])
        self.assertEqual(self.client.get(url).context["form"].initial["to"], self.alex.address)

    def test_reply_keeps_thread_but_does_not_share_earlier_mail(self):
        original = self.send()
        self.client.force_login(self.maya)
        source = self.maya.mailbox.get()
        self.compose(source=source.pk, mode="reply", to="alex, sams")
        reply = Message.objects.get(sender=self.maya)
        self.assertEqual(reply.thread_id, original.thread_id)
        self.client.force_login(self.sam)
        response = self.client.get("/", {"open": self.sam.mailbox.get().pk})
        self.assertNotContains(response, original.body)

    def test_body_and_subject_are_escaped(self):
        self.send(subject="<b>Hi</b>", body="<script>alert(1)</script>")
        item = self.alex.mailbox.get()
        response = self.client.get("/", {"open": item.pk})
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<b>Hi</b>")
