"""The bot's settings, read and checked once. Bot code reads BotConfig, never django.conf.settings."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from family_bot.ai.catalog import CATALOG
from family_bot.ai.ports import Task

_REQUIRED_SECRETS = ("TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY", "FAMILY_CHAT_ID")


@dataclass(frozen=True)
class Route:
    """The model, and how hard it should think, for one task."""

    model_id: str
    effort: str


@dataclass(frozen=True)
class BotConfig:
    telegram_bot_token: str
    anthropic_api_key: str
    family_chat_id: int
    timezone: ZoneInfo
    monthly_budget_usd: Decimal
    routes: Mapping[Task, Route]

    @classmethod
    def from_settings(cls) -> "BotConfig":
        """Build the config, or fail with every problem listed, so a bad deploy stops at start."""
        problems = [f"{name} is not set" for name in _REQUIRED_SECRETS if not getattr(settings, name)]

        try:
            family_chat_id = int(settings.FAMILY_CHAT_ID)
        except ValueError:
            family_chat_id = 0
            if settings.FAMILY_CHAT_ID:
                problems.append("FAMILY_CHAT_ID must be a number, for example -1001234567890")

        try:
            budget = Decimal(settings.AI_MONTHLY_BUDGET_USD)
        except InvalidOperation:
            budget = Decimal(0)
            problems.append("AI_MONTHLY_BUDGET_USD must be a number")

        routes: dict[Task, Route] = {}
        for task in Task:
            route = settings.AI_ROUTES.get(task.value)
            if route is None:
                problems.append(f"AI_ROUTES has no route for {task.value}")
            elif route["model"] not in CATALOG:
                problems.append(f"AI_ROUTES[{task.value}] names {route['model']}, which is not in the catalog")
            else:
                routes[task] = Route(model_id=route["model"], effort=route["effort"])

        if problems:
            raise ImproperlyConfigured("Family bot config: " + "; ".join(problems))
        return cls(
            telegram_bot_token=settings.TELEGRAM_BOT_TOKEN,
            anthropic_api_key=settings.ANTHROPIC_API_KEY,
            family_chat_id=family_chat_id,
            timezone=ZoneInfo(settings.FAMILY_TIMEZONE),
            monthly_budget_usd=budget,
            routes=routes,
        )
