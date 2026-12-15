"""Import fictional inbound mail locally, without sending to any provider."""
from collections import Counter
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from mail.ml.predict import classify
from mail.models import MailboxItem, Message

# Reserved example domains. These identities cannot sign in or receive replies.
SAMPLES = [
    ("riya@studio.example", "Riya Sen", "Team meeting tomorrow at 10",
     "Please review the agenda before our meeting. We will start with the new inbox design and then discuss the launch plan."),
    ("offers@fern.example", "Fern Market", "Exclusive summer sale",
     "Enjoy 50% off your next purchase. Shop now and explore our summer collection."),
    ("winner@draw.example", "Prize Desk", "Congratulations! You won a free cash prize",
     "Click here to claim now! Free cash for the lucky winner. Offer expires today."),
    ("amit@campus.example", "Amit Rao", "Project presentation schedule",
     "Hi Chethan,\n\nYour project presentation is confirmed for Thursday at 2 PM in room 204. Please bring your laptop and a copy of your report.\n\nAmit"),
    ("news@trail.example", "Trail Notes", "Weekly newsletter | Exclusive offers inside",
     "Discover our exclusive travel offers, special discounts and the latest updates in this week's newsletter."),
    ("cash@bonus.example", "Fast Cash", "Earn money from home today",
     "Free money guaranteed. Earn cash fast! Click here to get started. Click here to remove your address."),
    ("leena@lab.example", "Leena Thomas", "Notes from our model review",
     "The evaluation looks good. Could you add the confusion matrix to the slides and explain why you chose macro F1?"),
    ("club@paper.example", "Paper Club", "Exclusive discounts for members",
     "Enjoy our exclusive summer sale and special offers. Save 30% on your next purchase this weekend."),
    ("rewards@draw.example", "Rewards Center", "Claim your free bonus now",
     "You have won a cash prize. Click here for your free reward. Click here to be removed from this mailing list."),
    ("rohan@studio.example", "Rohan Das", "Lunch on Friday?",
     "Can we meet for lunch at the cafe near the office? I should be free by 1 PM."),
    ("news@trail.example", "Trail Notes", "Your monthly newsletter",
     "Welcome to our monthly newsletter! Explore the latest updates, upcoming events and exclusive offers for our members."),
    ("riya@studio.example", "Riya Sen", "Launch checklist and next steps",
     "Please check the mobile layout and share your feedback with the design team by Monday. Thanks for your help!"),
]


class Command(BaseCommand):
    help = "Add fictional inbound messages to one local inbox. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, *args, username, **options):
        if not settings.DEBUG:
            raise CommandError("Sample inbox requires debug mode.")
        recipient = User.objects.select_for_update().filter(username=username, is_active=True).first()
        if not recipient:
            raise CommandError("Choose an existing active account.")
        counts = Counter()
        now = timezone.now()
        for index, (address, name, subject, body) in enumerate(SAMPLES):
            key = uuid5(NAMESPACE_URL, f"gomail:sample:{recipient.pk}:{address}:{subject}")
            if Message.objects.filter(pk=key).exists():
                continue
            sender, created = User.objects.get_or_create(
                username=address, defaults={"display_name": name, "is_active": False}
            )
            if created:
                sender.set_unusable_password()
                sender.save(update_fields=["password"])
            elif sender.is_active or sender.has_usable_password() or sender.display_name != name:
                raise CommandError("Sample identity already in use.")
            prediction = classify(subject, body)
            if not prediction:
                raise CommandError("Train the model before importing these samples.")
            sent = now - timedelta(minutes=3 + index * index * 19)
            message = Message.objects.create(
                pk=key, sender=sender, to=recipient.address, subject=subject, body=body, sent_at=sent
            )
            MailboxItem.objects.create(
                message=message, owner=recipient, role=MailboxItem.Role.RECIPIENT,
                folder=MailboxItem.Folder.INBOX, received_at=sent, is_read=index >= 6,
                is_starred=index in (0, 6), **prediction,
            )
            counts[prediction["category"]] += 1
        self.stdout.write(f"Added {sum(counts.values())} messages for {username} {dict(counts)}")
