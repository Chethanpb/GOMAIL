from django.conf import settings
from django.core.exceptions import ValidationError

from accounts.models import User

MAX_RECIPIENTS = 30


def parse_addresses(text):
    """Accept usernames or full addresses separated by commas or semicolons."""
    addresses = []
    for value in text.replace(";", ",").split(","):
        address = value.strip().lower()
        if not address:
            continue
        if "@" not in address:
            address = f"{address}@{settings.MAIL_DOMAIN}"
        addresses.append(address)
    return addresses


def resolve_recipients(message):
    """Keep the first role for each address, in To, Cc, Bcc order."""
    recipients = {}
    groups = {}
    for field in ("to", "cc", "bcc"):
        groups[field] = []
        for address in parse_addresses(getattr(message, field)):
            if address in recipients:
                continue
            username, separator, domain = address.partition("@")
            if not separator or domain != settings.MAIL_DOMAIN:
                raise ValidationError(f"Only @{settings.MAIL_DOMAIN} addresses can receive mail here.")
            recipients[address] = username
            groups[field].append(address)

    if not recipients:
        raise ValidationError("Add at least one recipient.")
    if len(recipients) > MAX_RECIPIENTS:
        raise ValidationError(f"Send to at most {MAX_RECIPIENTS} people at a time.")

    users = User.objects.filter(is_active=True, username__in=recipients.values())
    by_name = users.in_bulk(field_name="username")
    resolved = []
    for address, username in recipients.items():
        if username not in by_name:
            raise ValidationError(f"No active GOMAIL account found for {address}.")
        resolved.append(by_name[username])

    for field, addresses in groups.items():
        normalized = ", ".join(addresses)
        if len(normalized) > 2000:
            raise ValidationError(f"The {field.upper()} address list is too long.")
        setattr(message, field, normalized)
    return resolved
