from django.contrib import admin
from .models import Activity, Message, Reply


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created", "replied")
    search_fields = ("name", "email", "message")


@admin.register(Reply)
class ReplyAdmin(admin.ModelAdmin):
    list_display = ("message", "sender", "sent", "created")


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("created", "username", "action", "detail", "ip")
    list_filter = ("action", "username")
    search_fields = ("username", "detail")
    date_hierarchy = "created"