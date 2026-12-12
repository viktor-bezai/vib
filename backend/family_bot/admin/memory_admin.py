from django.contrib import admin

from family_bot.models import Memory


@admin.register(Memory)
class MemoryAdmin(admin.ModelAdmin):
    list_display = ("kind", "text", "about", "said_by", "date", "created_at")
    list_filter = ("kind", "about")
    list_select_related = ("about", "said_by")
    search_fields = ("text",)
    raw_id_fields = ("source_message",)
