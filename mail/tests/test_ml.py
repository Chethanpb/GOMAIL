from unittest import skipUnless
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from sklearn.svm import LinearSVC

from mail.ml.data import dataset
from mail.ml.predict import explain
from mail.ml.text import MODEL, prepare
from mail.ml.train import pipeline
from mail.services.actions import apply_action
from .base import MailTestCase


class TrainingTests(SimpleTestCase):
    def test_normalization_and_groups(self):
        self.assertEqual(prepare("MEET 12", "https://test.org a@example.org"), "meet number url address")
        rows = dataset([
            ("Meet 1", "hello", "primary"), ("Meet 2", "hello", "primary"),
            ("Re: Meet 1", "later", "primary"), ("Deal", "sale", "spam"),
            ("Deal", "sale", "promotions"),
        ])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][2], rows[1][2])

    def test_real_pipeline_terms_and_unknown_input(self):
        model = pipeline(LinearSVC()).fit(
            ["project agenda", "exclusive sale", "cash prize"] * 3,
            ["primary", "promotions", "spam"] * 3,
        )
        result = explain(model, "exclusive sale")
        self.assertEqual(result["category"], "promotions")
        self.assertIn("sale", result["signals"])
        self.assertEqual(explain(model, "zzzz"), {})


class ClassificationTests(MailTestCase):
    @patch("mail.services.delivery.classify")
    def test_recipient_filter_and_private_correction(self, classify):
        classify.return_value = {"prediction": "spam", "category": "spam", "signals": ["prize"]}
        message = self.send(bcc=self.sam.address)
        classify.assert_called_once_with(message.subject, message.body)
        self.assertFalse(self.alex.mailbox.get().category)
        item = self.maya.mailbox.get()
        self.client.force_login(self.maya)
        url = reverse("mail:inbox")
        view = self.client.get(url, {"folder": "spam", "open": item.pk})
        self.assertContains(view, "prize")
        self.assertEqual(view.context["page"].paginator.count, 1)
        self.client.post(reverse("mail:action"), {
            "items": [item.pk, self.sam.mailbox.get().pk], "action": "category:primary",
        })
        item.refresh_from_db()
        self.assertEqual((item.category, item.prediction), ("primary", "spam"))
        self.assertEqual(self.sam.mailbox.get().category, "spam")
        self.assertFalse(self.client.get(url, {"folder": "spam"}).context["page"].object_list)
        apply_action(self.maya, [item.pk], "archive")
        self.assertFalse(self.client.get(url, {"folder": "primary"}).context["page"].object_list)

    @patch("mail.ml.predict.load_model", return_value=None)
    def test_missing_model(self, load):
        self.send()
        self.assertEqual(self.maya.mailbox.get().category, "")

    @patch("mail.ml.predict.load_model", side_effect=ValueError)
    def test_damaged_model(self, load):
        with self.assertLogs("mail.ml.predict", level="WARNING"):
            self.send()
        self.assertEqual(self.maya.mailbox.get().folder, "inbox")

    @skipUnless(MODEL.exists(), "Train locally to test the saved model")
    def test_saved_artifact(self):
        for subject, category in [
            ("Team meeting tomorrow at 10 please review the agenda", "primary"),
            ("Exclusive summer sale enjoy 50% off your next purchase shop now", "promotions"),
            ("Congratulations you won a free cash prize click here to claim now", "spam"),
        ]:
            message = self.send(subject=subject, body="")
            item = self.maya.mailbox.get(message=message)
            self.assertEqual(item.category, category)
            self.assertTrue(item.signals)
