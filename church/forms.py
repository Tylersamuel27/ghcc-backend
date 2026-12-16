from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.hashers import check_password

from .audit import log
from .codes import normalize



import re

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError

DEPARTMENTS = [
    ("", "Choose a department"),
    ("Pastoral care", "Pastoral care"),
    ("Secretariat", "Secretariat"),
    ("Media", "Media"),
    ("Choir and worship", "Choir and worship"),
    ("Ushering and protocol", "Ushering and protocol"),
    ("Children's ministry", "Children's ministry"),
    ("Youth ministry", "Youth ministry"),
    ("Other", "Other"),
]


class SignupForm(forms.Form):
    full_name = forms.CharField(label="Full name", max_length=120)
    username = forms.CharField(label="Username", max_length=150, validators=[UnicodeUsernameValidator()])
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Phone number", max_length=30)
    department = forms.ChoiceField(label="Department", choices=DEPARTMENTS)
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Password again", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    access_code = forms.CharField(label="Invitation code", widget=forms.PasswordInput(attrs={"autocomplete": "off"}))

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if not re.fullmatch(r"\+?[0-9 ()-]{7,20}", phone):
            raise forms.ValidationError("Enter a valid phone number.")
        return phone

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords do not match.")
        elif p1:
            try:
                validate_password(p1)
            except ValidationError as e:
                self.add_error("password1", e)
        return data


class OwnerLoginForm(forms.Form):
    username = forms.CharField(label="Username", max_length=150)
    password = forms.CharField(label="Password", widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))



class StaffAuthForm(AuthenticationForm):
    login_code = forms.CharField(required=False)

    def clean(self):
        cleaned = super().clean()
        user = self.get_user()
        if user is not None and not user.is_superuser:
            profile = getattr(user, "profile", None)
            code = normalize(self.cleaned_data.get("login_code", ""))
            ok = bool(profile and profile.login_code_hash and code
                      and check_password(code, profile.login_code_hash))
            if not ok:
                self.user_cache = None
                log(self.request, "login_code_failed", f"tried username: {user.get_username()}")
                raise forms.ValidationError("Wrong username, password or login code.", code="invalid_login")
        return cleaned