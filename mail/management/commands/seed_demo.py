"""Create a small local inbox for exploring GOMAIL without an external provider."""

from datetime import timedelta
from secrets import token_urlsafe

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from mail.models import Message
from mail.services.delivery import deliver

PEOPLE = [
    ("tara", "Tara Shah"),
    ("arjun", "Arjun Rao"),
    ("maya", "Maya Thomas"),
    ("dev", "Dev Joshi"),
    ("leah", "Leah Park"),
    ("noor", "Noor Ali"),
]

LETTERS = [
    ("arjun", "Friday design review", "Hi Tara,\n\nCan we start at 11 on Friday? I attached the agenda. Please add any open questions.\n\nArjun"),
    ("maya", "Photos from the weekend", "The light was perfect at the lake. Shall we go again in January?"),
    ("dev", "Release checklist", "I finished testing account creation and password changes. Could you check the mobile inbox?"),
    ("leah", "Reading group", "I have three suggestions for our next book. Bring your picks on Thursday!"),
    ("noor", "Workshop sign-ups", "We have twelve people joining the first session. Could you reserve the small studio?"),
    ("maya", "Coffee next week?", "I will be near the station on Wednesday. Let me know if you are free around four."),
    ("arjun", "Updated project brief", "The client approved the revised brief. I added the delivery dates to our calendar."),
    ("dev", "Thanks for the review", "Your comments on the draft flow helped. The fix is ready to try."),
]


@transaction.atomic
def create_demo():
    if not settings.DEBUG or User.objects.exists():
        raise CommandError("Demo data requires debug mode and an empty user table.")

    password = token_urlsafe(15)
    users = {}
    for username, name in PEOPLE:
        users[username] = User.objects.create_user(username, password=password, display_name=name)

    tara = users["tara"]
    work = tara.labels.create(name="Work", color="violet")
    personal = tara.labels.create(name="Personal", color="green")
    tara.labels.create(name="Travel", color="coral")

    for index, (sender, subject, body) in enumerate(LETTERS):
        draft = Message.objects.create(sender=users[sender], to=tara.address, subject=subject, body=body)
        if index == 0:
            agenda = b"11:00 - Inbox walkthrough\n11:20 - Mobile review\n11:40 - Next steps"
            draft.attachments.create(name="agenda.txt", size=len(agenda), data=agenda)

        message = deliver(draft, users[sender])
        timestamp = timezone.now() - timedelta(minutes=12 + index * index * 55)
        message.sent_at = timestamp
        message.save(update_fields=["sent_at"])
        message.copies.update(received_at=timestamp)
        item = message.copies.get(owner=tara)
        item.is_read = index not in (0, 2, 4)
        item.is_starred = index in (0, 3)
        item.save(update_fields=["is_read", "is_starred"])
        if index in (0, 2, 4):
            item.labels.add(work)
        if index in (1, 3):
            item.labels.add(personal)

    Message.objects.create(sender=tara, to="noor", subject="Studio booking", body="I checked the calendar.")
    return tara.address, password


class Command(BaseCommand):
    help = "Seed an empty local database with fictional mail and a random password."

    def handle(self, *args, **options):
        address, password = create_demo()
        self.stdout.write(f"Sign in as {address}")
        self.stdout.write(f"Local demo password for all demo users: {password}")
