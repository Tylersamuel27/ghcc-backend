from datetime import timedelta

from django.utils import timezone

from .models import Activity


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR") or None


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