from django.db import models
from django.db.models.functions import Lower


class Topic(models.Model):
    """What a memory is about ("счета", "машина", "здоровье"), so a growing knowledge base stays organized and can
    be exported by topic. Data, not code: the AI reuses a topic or adds one when none fits.
    """

    name = models.CharField(max_length=40, unique=True, help_text="Short, in Russian, lower case.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "family_bot_topics"
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(condition=models.Q(name=Lower("name")), name="topic_name_lower_case"),
        ]

    def __str__(self) -> str:
        return self.name
