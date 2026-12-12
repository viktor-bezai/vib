"""The bot's settings, read and checked once. Bot code reads BotConfig, never django.conf.settings."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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
        family_chat_id = _chat_id(settings.FAMILY_CHAT_ID, problems)
        if settings.FAMILY_BOT_PRIVATE_CHAT_ONLY and family_chat_id < 0:
            # Telegram gives groups negative ids and private chats the person's (positive) user id.
            problems.append("FAMILY_CHAT_ID is a group; a local run may only use a private chat with the dev bot")
        zone = _timezone(settings.FAMILY_TIMEZONE, problems)
        budget = _budget(settings.AI_MONTHLY_BUDGET_USD, problems)
        routes = _routes(settings.AI_ROUTES, problems)
        if problems:
            local = " (locally they come from DEV_TELEGRAM_BOT_TOKEN and DEV_FAMILY_CHAT_ID)"
            hint = local if settings.FAMILY_BOT_PRIVATE_CHAT_ONLY else ""
            raise ImproperlyConfigured("Family bot config: " + "; ".join(problems) + hint)
        return cls(
            telegram_bot_token=settings.TELEGRAM_BOT_TOKEN,
            anthropic_api_key=settings.ANTHROPIC_API_KEY,
            family_chat_id=family_chat_id,
            timezone=zone,
            monthly_budget_usd=budget,
            routes=routes,
        )


# Each reader returns a usable value or adds to `problems`, so one start reports every mistake.


def _chat_id(raw: str, problems: list[str]) -> int:
    try:
        return int(raw)
    except ValueError:
        if raw:
            problems.append("FAMILY_CHAT_ID must be a number, for example -1001234567890")
        return 0


def _timezone(name: str, problems: list[str]) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        problems.append(f"FAMILY_TIMEZONE {name!r} is not a known time zone")
        return ZoneInfo("UTC")


def _budget(raw: str, problems: list[str]) -> Decimal:
    try:
        budget = Decimal(raw)
    except InvalidOperation:
        budget = Decimal("NaN")
    if not budget.is_finite() or budget < 0:
        problems.append("AI_MONTHLY_BUDGET_USD must be a number, 0 or more")
        return Decimal(0)
    return budget


def _routes(raw: Mapping[str, Mapping[str, str]], problems: list[str]) -> dict[Task, Route]:
    routes: dict[Task, Route] = {}
    for task in Task:
        route = raw.get(task.value)
        if route is None:
            problems.append(f"AI_ROUTES has no route for {task.value}")
        elif not route.get("model") or not route.get("effort"):
            problems.append(f"AI_ROUTES[{task.value}] needs both a model and an effort")
        elif route["model"] not in CATALOG:
            problems.append(f"AI_ROUTES[{task.value}] names {route['model']}, which is not in the catalog")
        else:
            routes[task] = Route(model_id=route["model"], effort=route["effort"])
    return routes
