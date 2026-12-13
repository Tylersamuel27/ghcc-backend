import csv
from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import views as auth_views
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Message

staff = staff_member_required(login_url="/dashboard/login/")


@staff
def home(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    items = Message.objects.all()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(message__icontains=q))
    if status == "new":
        items = items.filter(replied=False)
    elif status == "replied":
        items = items.filter(replied=True)
    week_ago = timezone.now() - timedelta(days=7)
    return render(request, "church/dashboard.html", {
        "total": Message.objects.count(),
        "new": Message.objects.filter(replied=False).count(),
        "week": Message.objects.filter(created__gte=week_ago).count(),
        "items": items, "q": q, "status": status,
    })


@staff
def detail(request, pk):
    return render(request, "church/detail.html", {"m": get_object_or_404(Message, pk=pk)})


@staff
@require_POST
def toggle(request, pk):
    m = get_object_or_404(Message, pk=pk)
    m.replied = not m.replied
    m.save(update_fields=["replied"])
    return redirect("dash_detail", pk=pk)


@staff
@require_POST
def delete(request, pk):
    get_object_or_404(Message, pk=pk).delete()
    return redirect("dash_home")


def _safe(value):
    # Stops spreadsheet programs from running text that starts like a formula
    value = str(value)
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


@staff
def export(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="ghcc-messages.csv"'
    writer = csv.writer(response)
    writer.writerow(["Name", "Email", "Message", "Received", "Replied"])
    for m in Message.objects.all():
        writer.writerow([_safe(m.name), _safe(m.email), _safe(m.message),
                         timezone.localtime(m.created).strftime("%Y-%m-%d %H:%M"),
                         "yes" if m.replied else "no"])
    return response


urlpatterns = [
    path("", home, name="dash_home"),
    path("login/", auth_views.LoginView.as_view(template_name="church/login.html", next_page="/dashboard/"), name="dash_login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="/dashboard/login/"), name="dash_logout"),
    path("export/", export, name="dash_export"),
    path("message/<int:pk>/", detail, name="dash_detail"),
    path("message/<int:pk>/toggle/", toggle, name="dash_toggle"),
    path("message/<int:pk>/delete/", delete, name="dash_delete"),
]