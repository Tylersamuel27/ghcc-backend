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
    access_code = forms.CharField(label="Staff access code", widget=forms.PasswordInput(attrs={"autocomplete": "off"}))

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