from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .audit import log


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    log(request, "login", user=user)


@receiver(user_logged_out)
def on_logout(sender, request, user, **kwargs):
    if user:
        log(request, "logout", user=user)


@receiver(user_login_failed)
def on_failed(sender, credentials, request=None, **kwargs):
    if request is not None and not request.path.startswith("/owner/"):
        log(request, "login_failed", f"tried username: {credentials.get('username', '')}")