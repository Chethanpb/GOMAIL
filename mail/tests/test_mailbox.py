from django.test import Client
from django.urls import reverse

from mail.models import Label, Message
from mail.services.actions import apply_action
from .base import MailTestCase


class MailboxTests(MailTestCase):
    def test_opening_a_message_only_marks_that_copy_read(self):
        self.send(cc="sams")
        self.client.force_login(self.maya)
        response = self.client.get("/", {"open": self.maya.mailbox.get().pk})
        self.assertEqual(response.context["unread"], 0)
        self.assertTrue(self.maya.mailbox.get().is_read)
        self.assertFalse(self.sam.mailbox.get().is_read)

    def test_cross_account_read_and_write_are_denied(self):
        self.send()
        item = self.maya.mailbox.get()
        self.assertEqual(self.client.get("/", {"open": item.pk}).status_code, 404)
        self.client.post(reverse("mail:action"), {"items": [item.pk], "action": "trash"})
        item.refresh_from_db()
        self.assertEqual(item.folder, "inbox")

    def test_archive_trash_restore_and_permanent_delete(self):
        message = self.send()
        ids = [self.maya.mailbox.get().pk]
        for action in ("archive", "trash", "restore"):
            apply_action(self.maya, ids, action)
        self.assertEqual(self.maya.mailbox.get().folder, "archive")
        apply_action(self.maya, ids, "delete")
        self.assertTrue(self.maya.mailbox.exists())
        apply_action(self.maya, ids, "trash")
        apply_action(self.maya, ids, "delete")
        self.assertFalse(self.maya.mailbox.exists())
        self.assertEqual(self.alex.mailbox.get().message, message)
        sent_ids = [self.alex.mailbox.get().pk]
        apply_action(self.alex, sent_ids, "trash")
        apply_action(self.alex, sent_ids, "delete")
        self.assertFalse(Message.objects.exists())

    def test_labels_are_owner_only_and_removable(self):
        self.send()
        item = self.alex.mailbox.get()
        other = Label.objects.create(name="Other", owner=self.maya)
        action = reverse("mail:action")
        data = {"items": [item.pk], "action": "label", "label_id": other.pk}
        self.assertEqual(self.client.post(action, data).status_code, 404)
        self.client.post(reverse("mail:create-label"), {"name": "Work", "color": "blue"})
        label = self.alex.labels.get()
        data["label_id"] = label.pk
        self.client.post(action, data)
        response = self.client.get("/", {"folder": "label", "label": label.pk, "open": item.pk})
        self.assertContains(response, item.message.title)
        self.client.post(reverse("mail:delete-label", args=[label.pk]))
        self.assertFalse(item.labels.exists())
        self.assertTrue(self.alex.mailbox.exists())

    def test_bulk_and_search(self):
        self.send()
        self.send(subject="Recipe")
        self.client.force_login(self.maya)
        ids = list(self.maya.mailbox.values_list("pk", flat=True))
        self.client.post(reverse("mail:action"), {"action": "star", "items": ids})
        response = self.client.get("/", {"folder": "starred", "q": "Recipe"})
        self.assertEqual(response.context["page"].paginator.count, 1)
        self.assertEqual(self.maya.mailbox.filter(is_starred=True).count(), 2)

    def test_request_methods_and_csrf(self):
        self.assertEqual(self.client.get(reverse("mail:action")).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alex)
        self.assertEqual(client.post(reverse("mail:submit")).status_code, 403)
