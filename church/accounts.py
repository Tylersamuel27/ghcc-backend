from django.contrib import messages as flash
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .audit import client_ip, log, recent_failures
from .codes import digest, make_code, normalize
from .forms import SignupForm
from .models import Invite, StaffProfile

User = get_user_model()
CODE_FAILS = ["signup_code_failed"]
BAD_CODE = "That invitation code is not valid. It may already be used, cancelled or expired."


class InviteTaken(Exception):
    pass


@require_http_methods(["GET", "POST"])
def signup(request):
    if recent_failures(CODE_FAILS, client_ip(request)) >= 5 or recent_failures(CODE_FAILS) >= 20:
        return render(request, "church/signup.html", {"locked": True}, status=429)

    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        now = timezone.now()
        invite = Invite.objects.filter(
            digest=digest(d["access_code"]), used_at__isnull=True,
            revoked=False, expires__gt=now).first()
        if invite is None:
            log(request, "signup_code_failed", f"name: {d['full_name']}, username: {d['username']}")
            form.add_error("access_code", BAD_CODE)
        elif User.objects.filter(username__iexact=d["username"]).exists():
            form.add_error("username", "That username is taken. Please choose another.")
        else:
            login_code = make_code(2, 5)
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=d["username"], email=d["email"], password=d["password1"], is_staff=True)
                    StaffProfile.objects.create(
                        user=user, full_name=d["full_name"], phone=d["phone"], department=d["department"],
                        login_code_hash=make_password(normalize(login_code)))
                    claimed = Invite.objects.filter(
                        pk=invite.pk, used_at__isnull=True, revoked=False
                    ).update(used_by=user, used_at=now)
                    if not claimed:
                        raise InviteTaken
            except InviteTaken:
                form.add_error("access_code", BAD_CODE)
            else:
                log(request, "signup", f"{d['full_name']} ({d['department']}), invite: {invite.label or invite.pk}", user=user)
                request.session["new_login_code"] = login_code
                flash.success(request, "Your account was created.")
                return redirect("dash_welcome")
    return render(request, "church/signup.html", {"form": form})