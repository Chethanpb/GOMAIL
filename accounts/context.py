from django.conf import settings


def mail_domain(request):
    return {"mail_domain": settings.MAIL_DOMAIN}
