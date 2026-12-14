from django.db import models

from family_bot.managers.memory_manager import MemoryManager
from family_bot.models.chat_message import ChatMessage
from family_bot.models.family_member import FamilyMember
from family_bot.models.topic import Topic


class Memory(models.Model):
    """Something worth keeping after the raw chat is gone. Forgetting or replacing one archives it, never deletes:
    the family's history stays for export, and a wrong forget can be undone in the admin.
    """

    class Kind(models.TextChoices):
        FACT = "fact", "Fact"
        DATE = "date", "Date"  # A birthday or anniversary; it also gets a yearly event.
        RULE = "rule", "Rule"  # A standing wish for the bot. Shapes wording and timing, never permissions.
        PREFERENCE = "preference", "Preference"
        # One thing the morning brief holds, in the family's words ("погода в Лондоне и что надеть").
        BRIEF_ITEM = "brief_item", "Brief item"
        # When the brief comes, "HH:MM". At most one; with none, domain.brief.DEFAULT_BRIEF_TIME.
        BRIEF_TIME = "brief_time", "Brief time"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    text = models.TextField()
    date = models.DateField(null=True, blank=True, help_text="Only for the date kind.")
    # Null only for memories saved before topics; every new one gets one.
    topic = models.ForeignKey(Topic, null=True, blank=True, on_delete=models.PROTECT, related_name="memories")
    # PROTECT: who said what is part of the history. A member who leaves is made inactive, never deleted.
    about = models.ForeignKey(
        FamilyMember, null=True, blank=True, on_delete=models.PROTECT, related_name="memories_about"
    )
    said_by = models.ForeignKey(
        FamilyMember, null=True, blank=True, on_delete=models.PROTECT, related_name="memories_said"
    )
    # SET_NULL: the memory outlives its message, which is deleted after 7 days.
    source_message = models.ForeignKey(
        ChatMessage, null=True, blank=True, on_delete=models.SET_NULL, related_name="memories"
    )
    # The family's own words and what was read in a file (a picture or a PDF) in that message, kept after the chat is deleted:
    # `text` is the AI's short version and can lose a link or a number.
    source_text = models.TextField(blank=True)
    source_file_text = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True, blank=True, help_text="Set when forgotten or replaced.")
    replaced_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="replaced")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = MemoryManager()
    # Archived ones too: for the admin and the export.
    history = models.Manager()

    class Meta:
        db_table = "family_bot_memories"
        ordering = ("kind", "created_at")
        verbose_name_plural = "memories"
        # Django's own lookups (admin forms, links between memories, dumpdata) see archived ones too; our code
        # asks for `objects` by name, so it sees only memories in use.
        default_manager_name = "history"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind="date", date__isnull=False)
                | (~models.Q(kind="date") & models.Q(date__isnull=True)),
                name="memory_date_only_for_date_kind",
            ),
            models.CheckConstraint(
                condition=models.Q(replaced_by__isnull=True) | models.Q(archived_at__isnull=False),
                name="memory_replaced_is_archived",
            ),
            models.UniqueConstraint(
                fields=("kind",),
                condition=models.Q(kind="brief_time", archived_at__isnull=True),
                name="memory_one_brief_time_in_use",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.text[:60]}"
