from django.contrib import admin

from family_bot.models import Reminder


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("due_at", "kind", "event", "status", "attempts", "sent_at")
    list_filter = ("kind", "status")
    list_select_related = ("event",)
    date_hierarchy = "due_at"
    readonly_fields = ("attempts", "sent_at", "sent_message_id", "created_at")
