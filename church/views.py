import json
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .audit import client_ip, emails_sent_today, log, recent_failures
from .models import Message

MAX_PER_IP_10_MIN = 3
MAX_PER_IP_DAY = 10
MAX_ALL_HOUR = 40
MAX_AUTOREPLIES_PER_EMAIL_DAY = 2
AUTOREPLY_DAILY_CAP = 300      # Gmail allows about 500 a day, so we stop well before


def _note(request, detail):
    # log at most one blocked attempt per address every 10 minutes, so a flood cannot fill the log
    if recent_failures(["contact_blocked"], client_ip(request), minutes=10) == 0:
        log(request, "contact_blocked", detail)


@csrf_exempt
@require_POST
def contact(request):
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        return JsonResponse({"ok": False, "error": "Invalid request."}, status=400)

    if str(data.get("website", "")).strip():          # hidden trap field: only bots fill it
        _note(request, "trap field filled")
        return JsonResponse({"ok": True})

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    text = str(data.get("message", "")).strip()
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"ok": False, "error": "Please check your details."}, status=400)
    if not name or not text or len(name) > 120 or len(email) > 254 or len(text) > 3000:
        return JsonResponse({"ok": False, "error": "Please check your details."}, status=400)

    ip = client_ip(request)
    now = timezone.now()
    too_many_from_ip = bool(ip) and (
        Message.objects.filter(ip=ip, created__gte=now - timedelta(minutes=10)).count() >= MAX_PER_IP_10_MIN
        or Message.objects.filter(ip=ip, created__gte=now - timedelta(days=1)).count() >= MAX_PER_IP_DAY)
    too_many_overall = Message.objects.filter(created__gte=now - timedelta(hours=1)).count() >= MAX_ALL_HOUR
    if too_many_from_ip or too_many_overall:
        _note(request, "rate limit")
        return JsonResponse({"ok": False, "error": "Too many messages. Please try again later."}, status=429)

    repeats = Message.objects.filter(email__iexact=email, created__gte=now - timedelta(days=1)).count()
    Message.objects.create(name=name, email=email, message=text, ip=ip)

    if repeats < MAX_AUTOREPLIES_PER_EMAIL_DAY:           # stops the form being used to spam one inbox
        if emails_sent_today() >= AUTOREPLY_DAILY_CAP:
            _note(request, "daily email limit reached, auto-reply skipped")
        else:
            try:
                send_mail(
                    "We received your message - Great House Christian Center",
                    f"Dear {name},\n\n"
                    "Thank you for reaching out to Great House Christian Center (GHCC). "
                    "We have received your message and a member of our team will get back to you soon.\n\n"
                    "You are always welcome to join us:\n"
                    "Sundays 7:30 AM and 9:30 AM\n"
                    "Wednesdays 5:30 PM\n"
                    "Fridays 6:00 PM\n\n"
                    "God bless you.\n"
                    "The GHCC Family",
                    None,
                    [email],
                )
                log(request, "autoreply_sent", f"to {email}")
            except Exception as e:
                log(request, "autoreply_failed", str(e)[:200])

    return JsonResponse({"ok": True})