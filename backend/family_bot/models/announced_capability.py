from django.db import models


class AnnouncedCapability(models.Model):
    """An ability the family already knows about: told in an announcement, or had before announcements began.

    Each start compares the features' `capabilities` with these, so a release tells the family only what is new.
    """

    text = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "family_bot_announced_capabilities"
        ordering = ("created_at",)

    def __str__(self) -> str:
        return self.text
