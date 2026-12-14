from django.db import models

from family_bot.ai.ports import Task
from family_bot.managers.ai_usage_manager import AIUsageManager


class AIUsage(models.Model):
    """One AI call: what it was for and what it cost. The monthly budget is summed from these."""

    task = models.CharField(max_length=32, choices=[(task.value, task.name.replace("_", " ").title()) for task in Task])
    model_id = models.CharField(max_length=64)
    input_tokens = models.PositiveIntegerField()
    output_tokens = models.PositiveIntegerField()
    cache_read_tokens = models.PositiveIntegerField(default=0)
    cache_write_tokens = models.PositiveIntegerField(default=0)
    web_searches = models.PositiveIntegerField(default=0)
    audio_seconds = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=8)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AIUsageManager()

    class Meta:
        db_table = "family_bot_ai_usage"
        ordering = ("-created_at",)
        verbose_name = "AI usage"
        verbose_name_plural = "AI usage"

    def __str__(self) -> str:
        return f"{self.task} {self.model_id} ${self.cost_usd}"
