from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from family_bot.domain import normalize_username


class FamilyMember(models.Model):
    """A person in the family chat: how to tag them and what to call them."""

    telegram_username = models.CharField(max_length=32, unique=True, help_text="Without @, in lower case.")
    # Filled the first time the person writes, so the bot can tag them even without a username.
    telegram_user_id = models.BigIntegerField(unique=True, null=True, blank=True)
    display_name = models.CharField(max_length=64, help_text="The name the bot calls them. They choose it.")
    nicknames = models.JSONField(default=list, blank=True, help_text="Other names the family uses for them.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "family_bot_members"
        ordering = ("display_name",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(telegram_username=Lower("telegram_username")),
                name="family_member_username_lower_case",
            ),
        ]

    def __str__(self) -> str:
        return self.display_name

    def save(self, *args, **kwargs) -> None:
        # In save, not clean: members are also created in code, which skips clean().
        self.telegram_username = normalize_username(self.telegram_username)
        super().save(*args, **kwargs)

    def clean(self) -> None:
        if not isinstance(self.nicknames, list) or not all(isinstance(name, str) for name in self.nicknames):
            raise ValidationError({"nicknames": 'A list of names, for example ["Поля", "Полинка"].'})
