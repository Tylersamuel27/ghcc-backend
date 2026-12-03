import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from .models import Message

@csrf_exempt
@require_POST
def contact(request):
    try:
        data = json.loads(request.body)
        name = data.get("name", "").strip()
        email = data.get("email", "").strip()
        text = data.get("message", "").strip()
        validate_email(email)
    except (ValueError, ValidationError):
        return JsonResponse({"ok": False, "error": "Please check your details."}, status=400)
    if not name or not text:
        return JsonResponse({"ok": False, "error": "Name and message are required."}, status=400)

    Message.objects.create(name=name, email=email, message=text)

    try:
        send_mail(
            "We received your message - Great House Christian Center",
            f"Dear {name},\n\n"
            "Thank you for reaching out to Great House Christian Center (GHCC). "
            "We have received your message and a member of our team will get back to you soon.\n\n"
            "You are always welcome to join us:\n"
            "Sundays 7:30 AM and 9:30 AM\n"
            "Wednesdays 5:30 PM\n"
            "Fridays 6:00 PM\n\n"
            "God bless you.\n"
            "The GHCC Family",
            None,
            [email],
        )
    except Exception as e:
        print("EMAIL ERROR:", e)

    return JsonResponse({"ok": True})