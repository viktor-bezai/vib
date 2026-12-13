from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from family_bot.models import Topic


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    """Renaming a topic here renames it for every memory; two topics are merged by moving memories, then deleting."""

    list_display = ("name", "memory_count", "created_at")
    search_fields = ("name",)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return super().get_queryset(request).annotate(memory_count=Count("memories"))

    @admin.display(ordering="memory_count")
    def memory_count(self, topic: Topic) -> int:
        return topic.memory_count
