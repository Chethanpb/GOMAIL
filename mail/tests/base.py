import uuid

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from mail.models import Message
from mail.services.delivery import deliver


class MailTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alex = User.objects.create_user("alex", display_name="Alex P")
        cls.maya = User.objects.create_user("maya", display_name="Maya D")
        cls.sam = User.objects.create_user("sams", display_name="Sam K")

    def setUp(self):
        self.client.force_login(self.alex)

    def send(self, **changes):
        fields = {
            "sender": self.alex,
            "to": self.maya.address,
            "subject": "Project notes",
            "body": "Please check the agenda.",
        }
        fields.update(changes)
        draft = Message.objects.create(**fields)
        return deliver(draft, draft.sender)

    def compose(self, **changes):
        fields = {
            "draft_id": str(uuid.uuid4()),
            "version": 0,
            "action": "send",
            "to": self.maya.address,
            "subject": "Weekend plans",
            "body": "Free on Saturday?",
        }
        fields.update(changes)
        return self.client.post(reverse("mail:submit"), fields)
