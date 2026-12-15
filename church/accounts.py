from django.contrib import messages as flash
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .audit import client_ip, log, recent_failures
from .forms import SignupForm
from .models import SiteSetting, StaffProfile

User = get_user_model()
CODE_FAILS = ["signup_code_failed"]


@require_http_methods(["GET", "POST"])
def signup(request):
    setting = SiteSetting.get()
    if not setting.access_code_hash:
        return render(request, "church/signup.html", {"closed": True})
    if recent_failures(CODE_FAILS, client_ip(request)) >= 5 or recent_failures(CODE_FAILS) >= 20:
        return render(request, "church/signup.html", {"locked": True}, status=429)

    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if not check_password(d["access_code"], setting.access_code_hash):
            log(request, "signup_code_failed", f"name: {d['full_name']}, username: {d['username']}")
            form.add_error("access_code", "That staff access code is not correct.")
        elif User.objects.filter(username__iexact=d["username"]).exists():
            form.add_error("username", "That username is taken. Please choose another.")
        else:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=d["username"], email=d["email"], password=d["password1"], is_staff=True)
                StaffProfile.objects.create(
                    user=user, full_name=d["full_name"], phone=d["phone"], department=d["department"])
            log(request, "signup", f"{d['full_name']} ({d['department']})", user=user)
            flash.success(request, "Your account was created. Please log in.")
            return redirect("dash_login")
    return render(request, "church/signup.html", {"form": form}) 