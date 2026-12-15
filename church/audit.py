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