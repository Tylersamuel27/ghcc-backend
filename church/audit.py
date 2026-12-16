from datetime import timedelta

from django.utils import timezone

from .models import Activity


def client_ip(request):
    # the last address in the list was added by the server's own proxy, so a visitor cannot fake it
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    parts = [p.strip() for p in forwarded.split(",") if p.strip()]
    return (parts[-1] if parts else request.META.get("REMOTE_ADDR")) or None


def log(request, action, detail="", user=None):
    user = user or (request.user if request.user.is_authenticated else None)
    Activity.objects.create(
        user=user,
        username=user.get_username() if user else "(not logged in)",
        action=action, detail=detail[:300], ip=client_ip(request))


def recent_failures(actions, ip=None, minutes=15, detail=None):
    since = timezone.now() - timedelta(minutes=minutes)
    qs = Activity.objects.filter(action__in=actions, created__gte=since)
    if ip:
        qs = qs.filter(ip=ip)
    if detail:
        qs = qs.filter(detail__iexact=detail)
    return qs.count()


def emails_sent_today():
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Activity.objects.filter(action__in=["autoreply_sent", "reply_sent"], created__gte=start).count()