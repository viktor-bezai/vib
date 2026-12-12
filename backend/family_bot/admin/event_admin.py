from django.contrib import admin

from family_bot.models import Event, Reminder


class ReminderInline(admin.TabularInline):
    model = Reminder
    extra = 0
    fields = ("kind", "due_at", "status", "sent_at")
    readonly_fields = ("sent_at",)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("starts_on", "starts_at", "title", "recurrence", "status")
    list_filter = ("status",)
    search_fields = ("title",)
    date_hierarchy = "starts_on"
    filter_horizontal = ("people",)
    raw_id_fields = ("source_message",)
    inlines = (ReminderInline,)
