import csv
from datetime import timedelta

from django.contrib import messages as flash
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import views as auth_views
from django.core.mail import send_mail
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_POST

from .audit import log
from .models import Message, Reply
from .accounts import signup

staff = staff_member_required(login_url="/dashboard/login/")


def owner_only(view):
    @staff
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            flash.error(request, "Only the owner can do that.")
            return redirect("dash_home")
        return view(request, *args, **kwargs)
    return wrapper


def who(m):
    return f"{m.name} <{m.email}>"


@staff
def home(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    items = Message.objects.all()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(message__icontains=q))
        log(request, "search", q)
    if status == "new":
        items = items.filter(replied=False)
    elif status == "replied":
        items = items.filter(replied=True)
    elif status == "delete":
        items = items.filter(delete_requested=True)
    week_ago = timezone.now() - timedelta(days=7)
    return render(request, "church/dashboard.html", {
        "total": Message.objects.count(),
        "new": Message.objects.filter(replied=False).count(),
        "week": Message.objects.filter(created__gte=week_ago).count(),
        "items": items, "q": q, "status": status,
    })


@staff
def detail(request, pk):
    m = get_object_or_404(Message, pk=pk)
    log(request, "view_message", who(m))
    return render(request, "church/detail.html", {"m": m})


@staff
@require_POST
def reply(request, pk):
    m = get_object_or_404(Message, pk=pk)
    body = request.POST.get("body", "").strip()
    if not body:
        flash.error(request, "Please write a reply first.")
        return redirect("dash_detail", pk=pk)
    r = Reply(message=m, sender=request.user, body=body)
    try:
        send_mail(
            "Re: your message to Great House Christian Center",
            f"Dear {m.name},\n\n{body}\n\nGod bless you.\nGreat House Christian Center",
            None, [m.email])
        r.sent = True
        m.replied = True
        m.save(update_fields=["replied"])
        flash.success(request, "Reply sent.")
        log(request, "reply_sent", f"to {who(m)}")
    except Exception as e:
        r.error = str(e)[:300]
        flash.error(request, "The email could not be sent. Please try again.")
        log(request, "reply_failed", f"to {m.email}: {r.error}")
    r.save()
    return redirect("dash_detail", pk=pk)


@staff
@require_POST
def toggle(request, pk):
    m = get_object_or_404(Message, pk=pk)
    m.replied = not m.replied
    m.save(update_fields=["replied"])
    log(request, "mark_replied" if m.replied else "mark_not_replied", who(m))
    return redirect("dash_detail", pk=pk)


@staff
@require_POST
def suggest_delete(request, pk):
    m = get_object_or_404(Message, pk=pk)
    m.delete_requested = True
    m.delete_reason = request.POST.get("reason", "").strip()[:200]
    m.delete_requested_by = request.user
    m.save()
    log(request, "delete_suggested", f"{who(m)} reason: {m.delete_reason}")
    flash.success(request, "Your suggestion was sent to the owner.")
    return redirect("dash_detail", pk=pk)


@owner_only
@require_POST
def delete(request, pk):
    m = get_object_or_404(Message, pk=pk)
    log(request, "message_deleted", who(m))
    m.delete()
    return redirect("dash_home")


@owner_only
@require_POST
def keep(request, pk):
    m = get_object_or_404(Message, pk=pk)
    m.delete_requested = False
    m.delete_reason = ""
    m.delete_requested_by = None
    m.save()
    log(request, "delete_rejected", who(m))
    return redirect("dash_detail", pk=pk)


def _safe(value):
    value = str(value)
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


@staff
def export(request):
    log(request, "export_csv", f"{Message.objects.count()} messages")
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
    path("message/<int:pk>/reply/", reply, name="dash_reply"),
    path("message/<int:pk>/toggle/", toggle, name="dash_toggle"),
    path("message/<int:pk>/suggest-delete/", suggest_delete, name="dash_suggest"),
    path("message/<int:pk>/delete/", delete, name="dash_delete"),
    path("message/<int:pk>/keep/", keep, name="dash_keep"),
    path("signup/", signup, name="dash_signup"),
]