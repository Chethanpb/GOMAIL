import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Label",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=30)),
                ("color", models.CharField(
                    choices=[("violet", "Violet"), ("blue", "Blue"), ("coral", "Coral"),
                             ("green", "Green"), ("gold", "Gold")],
                    default="violet", max_length=10,
                )),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="labels", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Message",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("thread_id", models.UUIDField(db_index=True, default=uuid.uuid4)),
                ("subject", models.CharField(blank=True, max_length=200)),
                ("body", models.TextField(blank=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("to", models.CharField(blank=True, max_length=2000)),
                ("cc", models.CharField(blank=True, max_length=2000)),
                ("bcc", models.CharField(blank=True, max_length=2000)),
                ("sender", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="outgoing", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="MailboxItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("author", "Author"), ("recipient", "Recipient")], max_length=10)),
                ("folder", models.CharField(
                    choices=[("inbox", "Inbox"), ("sent", "Sent"), ("archive", "Archive"), ("trash", "Trash")],
                    max_length=10,
                )),
                ("previous_folder", models.CharField(
                    blank=True, choices=[("inbox", "Inbox"), ("sent", "Sent"), ("archive", "Archive"), ("trash", "Trash")],
                    max_length=10,
                )),
                ("is_read", models.BooleanField(default=False)),
                ("is_starred", models.BooleanField(default=False)),
                ("received_at", models.DateTimeField()),
                ("labels", models.ManyToManyField(blank=True, related_name="items", to="mail.label")),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="copies", to="mail.message")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="mailbox", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-received_at", "-pk"]},
        ),
        migrations.CreateModel(
            name="Attachment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=180)),
                ("size", models.PositiveIntegerField()),
                ("data", models.BinaryField()),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attachments", to="mail.message")),
            ],
        ),
        migrations.AddConstraint(
            model_name="label",
            constraint=models.UniqueConstraint(fields=("owner", "name"), name="unique_mailbox_label"),
        ),
        migrations.AddIndex(
            model_name="message",
            index=models.Index(fields=["sender", "sent_at", "-updated_at"], name="mail_messag_sender__5ed7d0_idx"),
        ),
        migrations.AddIndex(
            model_name="mailboxitem",
            index=models.Index(fields=["owner", "folder", "-received_at"], name="mail_mailbo_owner_i_f6ccc5_idx"),
        ),
        migrations.AddIndex(
            model_name="mailboxitem",
            index=models.Index(fields=["owner", "is_starred", "-received_at"], name="mail_mailbo_owner_i_36a5c9_idx"),
        ),
        migrations.AddConstraint(
            model_name="mailboxitem",
            constraint=models.UniqueConstraint(fields=("owner", "message", "role"), name="one_copy_per_mailbox_role"),
        ),
    ]
