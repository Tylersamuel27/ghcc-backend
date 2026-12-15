import csv
import time
from datetime import date, timedelta
from functools import wraps

from django.contrib import messages as flash
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.hashers import make_password
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods

from .audit import client_ip, log, recent_failures
from .dashboard import _safe
from .forms import OwnerLoginForm
from .models import Activity, Message, Reply, SiteSetting

User = get_user_model()
IDLE_SECONDS = 30 * 60
LOGIN_FAILS = ["owner_login_failed", "owner_area_denied"]
SECURITY = ("login_failed", "owner_login_failed", "owner_area_denied", "signup_code_failed", "reply_failed")


def staff_qs():
    return User.objects.filter(is_staff=True, is_superuser=False)


def owner_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if user.is_authenticated and user.is_active and user.is_superuser and request.session.get("owner_ok"):
            if time.time() - request.session.get("owner_last", 0) < IDLE_SECONDS:
                request.session["owner_last"] = time.time()
                return view(request, *args, **kwargs)
            request.session.pop("owner_ok", None)
            flash.info(request, "You were signed out of the owner area after 30 minutes of no activity.")
        elif user.is_authenticated and not user.is_superuser:
            log(request, "owner_area_denied", f"tried to open {request.path}")
        return redirect("owner_login")
    return wrapper


@require_http_methods(["GET", "POST"])
def owner_login(request):
    ip = client_ip(request)
    if recent_failures(LOGIN_FAILS, ip) >= 5:
        return render(request, "church/owner_login.html", {"locked": True}, status=429)
    form = OwnerLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        name = form.cleaned_data["username"]
        user = authenticate(request, username=name, password=form.cleaned_data["password"])
        if user and user.is_superuser:
            login(request, user)
            request.session["owner_ok"] = True
            request.session["owner_last"] = time.time()
            log(request, "owner_login", user=user)
            return redirect("owner_home")
        if user:
            log(request, "owner_area_denied", f"{name} tried the owner login", user=user)
        else:
            log(request, "owner_login_failed", f"tried username: {name}")
        form.add_error(None, "Wrong username or password, or this account cannot use the owner area.")
    return render(request, "church/owner_login.html", {"form": form})


@require_POST
def owner_logout(request):
    logout(request)
    return redirect("owner_login")


@owner_required
def home(request):
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = timezone.now() - timedelta(days=7)
    staff = staff_qs()
    return render(request, "church/owner_home.html", {
        "msgs_today": Message.objects.filter(created__gte=start).count(),
        "replies_today": Reply.objects.filter(created__gte=start, sent=True).count(),
        "waiting": Message.objects.filter(replied=False).count(),
        "delete_requests": Message.objects.filter(delete_requested=True).count(),
        "staff_total": staff.count(),
        "staff_active": staff.filter(is_active=True).count(),
        "active_today": staff.filter(last_login__gte=start).count(),
        "alerts_week": Activity.objects.filter(created__gte=week_ago, action__in=SECURITY).count(),
        "latest": Activity.objects.all()[:15],
        "alerts": SECURITY,
    })


@owner_required
def staff_list(request):
    week_ago = timezone.now() - timedelta(days=7)
    people = (staff_qs().select_related("profile")
              .annotate(week=Count("activity", filter=Q(activity__created__gte=week_ago)))
              .order_by("-is_active", "username"))
    return render(request, "church/owner_staff.html", {"people": people})


@owner_required
def staff_detail(request, pk):
    person = get_object_or_404(staff_qs(), pk=pk)
    day = request.GET.get("day", "").strip()
    base = Activity.objects.filter(user=person)
    if day:
        try:
            base = base.filter(created__date=date.fromisoformat(day))
        except ValueError:
            day = ""
    return render(request, "church/owner_staff_detail.html", {
        "person": person, "day": day, "total": base.count(),
        "summary": base.order_by().values("action").annotate(n=Count("id")).order_by("-n"),
        "events": base.order_by("created" if day else "-created")[:200],
        "alerts": SECURITY,
    })


@owner_required
@require_POST
def staff_toggle(request, pk):
    person = get_object_or_404(staff_qs(), pk=pk)
    person.is_active = not person.is_active
    person.save(update_fields=["is_active"])
    log(request, "staff_enabled" if person.is_active else "staff_disabled", person.get_username())
    flash.success(request, f"{person.get_username()} is now {'active' if person.is_active else 'switched off'}.")
    return redirect("owner_staff_detail", pk=pk)


def filtered(request):
    qs = Activity.objects.all()
    who = request.GET.get("who", "").strip()
    action = request.GET.get("action", "").strip()
    q = request.GET.get("q", "").strip()
    if who:
        qs = qs.filter(username__icontains=who)
    if action:
        qs = qs.filter(action=action)
    if q:
        qs = qs.filter(detail__icontains=q)
    for key, op in (("start", "created__date__gte"), ("end", "created__date__lte")):
        value = request.GET.get(key, "").strip()
        if value:
            try:
                qs = qs.filter(**{op: date.fromisoformat(value)})
            except ValueError:
                pass
    return qs


@owner_required
def activity(request):
    qs = filtered(request)
    if request.GET.get("export"):
        rows = qs.count()
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="ghcc-activity.csv"'
        writer = csv.writer(response)
        writer.writerow(["Time", "Username", "Action", "Detail", "IP"])
        for a in qs.iterator():
            writer.writerow([timezone.localtime(a.created).strftime("%Y-%m-%d %H:%M:%S"),
                             _safe(a.username), a.action, _safe(a.detail), a.ip or ""])
        log(request, "export_activity", f"{rows} rows")
        return response
    params = request.GET.copy()
    params.pop("page", None)
    params.pop("export", None)
    return render(request, "church/owner_activity.html", {
        "page": Paginator(qs, 50).get_page(request.GET.get("page")),
        "qstring": params.urlencode(), "f": request.GET, "alerts": SECURITY,
        "actions": Activity.objects.order_by().values_list("action", flat=True).distinct().order_by("action"),
    })


@owner_required
@require_http_methods(["GET", "POST"])
def access_code(request):
    setting = SiteSetting.get()
    if request.method == "POST":
        if request.POST.get("clear"):
            setting.access_code_hash = ""
            setting.save()
            log(request, "access_code_cleared")
            flash.success(request, "Sign-up is now closed.")
            return redirect("owner_code")
        code = request.POST.get("code", "").strip()
        if len(code) < 8:
            flash.error(request, "Please use at least 8 characters.")
        else:
            setting.access_code_hash = make_password(code)
            setting.save()
            log(request, "access_code_changed")
            flash.success(request, "Staff access code saved. Share it only with your staff.")
            return redirect("owner_code")
    return render(request, "church/owner_code.html", {"is_set": bool(setting.access_code_hash)})


urlpatterns = [
    path("", home, name="owner_home"),
    path("login/", owner_login, name="owner_login"),
    path("logout/", owner_logout, name="owner_logout"),
    path("staff/", staff_list, name="owner_staff"),
    path("staff/<int:pk>/", staff_detail, name="owner_staff_detail"),
    path("staff/<int:pk>/toggle/", staff_toggle, name="owner_staff_toggle"),
    path("activity/", activity, name="owner_activity"),
    path("access-code/", access_code, name="owner_code"),
]