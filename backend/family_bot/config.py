"""The bot's settings, read and checked once. Bot code reads BotConfig, never django.conf.settings."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from family_bot.ai.catalog import CATALOG, ModelKind
from family_bot.ai.ports import ROUTED_TASKS, SPEECH_TASKS, Task
from family_bot.domain.call_names import normalize_name
from family_bot.domain.jokes import JokePolicy

_REQUIRED_SECRETS = ("TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "FAMILY_CHAT_ID")
_STORAGE_SECRETS = ("SPACES_ACCESS_KEY_ID", "SPACES_SECRET_ACCESS_KEY")
# A 1-hour cache costs 2x to write against 1.25x, so it pays only when calls often come 5-60 minutes apart.
_CACHE_TTLS = ("5m", "1h")
_DEFAULT_CACHE_TTL = "5m"


@dataclass(frozen=True)
class Route:
    """The model, how hard it should think (text models only, else empty), and the monthly budget for one task."""

    model_id: str
    effort: str
    monthly_budget_usd: Decimal
    # How long the prompt stays cached: "5m", or "1h" for a task whose calls come minutes to an hour apart.
    cache_ttl: str


@dataclass(frozen=True)
class MediaStorage:
    """The private Spaces bucket for kept photos and videos, and a key that may use only that bucket."""

    bucket: str
    region: str
    access_key_id: str
    secret_access_key: str


@dataclass(frozen=True)
class BotConfig:
    telegram_bot_token: str
    anthropic_api_key: str
    openai_api_key: str
    family_chat_id: int
    timezone: ZoneInfo
    routes: Mapping[Task, Route]
    jokes: JokePolicy
    call_names: frozenset[str]
    # What test runs may spend in a month, apart from the bot's own budgets.
    eval_budget_usd: Decimal
    media_storage: MediaStorage
    # The one person who may delete kept photos in the chat; None when it is not set, and then no one may.
    owner_user_id: int | None

    @classmethod
    def from_settings(cls) -> "BotConfig":
        """Build the config, or fail with every problem listed, so a bad deploy stops at start."""
        problems = [f"{name} is not set" for name in _REQUIRED_SECRETS if not getattr(settings, name)]
        family_chat_id = _chat_id(settings.FAMILY_CHAT_ID, problems)
        if settings.FAMILY_BOT_PRIVATE_CHAT_ONLY and family_chat_id < 0:
            # Telegram gives groups negative ids and private chats the person's (positive) user id.
            problems.append("FAMILY_CHAT_ID is a group; a local run may only use a private chat with the dev bot")
        zone = _timezone(settings.FAMILY_TIMEZONE, problems)
        routes = _routes(settings.AI_ROUTES, problems)
        jokes = _jokes(settings.FAMILY_BOT_JOKES, problems)
        call_names = _call_names(settings.FAMILY_BOT_CALL_NAMES, problems)
        eval_budget = _budget(settings.FAMILY_BOT_EVAL_BUDGET_USD, "FAMILY_BOT_EVAL_BUDGET_USD", problems)
        storage = _media_storage(problems)
        owner = _owner(settings.FAMILY_BOT_OWNER_ID, problems)
        if problems:
            local = " (locally they come from DEV_TELEGRAM_BOT_TOKEN, DEV_FAMILY_CHAT_ID and DEV_SPACES_*)"
            hint = local if settings.FAMILY_BOT_PRIVATE_CHAT_ONLY else ""
            raise ImproperlyConfigured("Family bot config: " + "; ".join(problems) + hint)
        return cls(
            telegram_bot_token=settings.TELEGRAM_BOT_TOKEN,
            anthropic_api_key=settings.ANTHROPIC_API_KEY,
            openai_api_key=settings.OPENAI_API_KEY,
            family_chat_id=family_chat_id,
            timezone=zone,
            routes=routes,
            jokes=jokes,
            call_names=call_names,
            eval_budget_usd=eval_budget,
            media_storage=storage,
            owner_user_id=owner,
        )


def family_timezone() -> ZoneInfo:
    """The family's time zone alone, for code that runs without the bot's secrets, like the admin."""
    problems: list[str] = []
    zone = _timezone(settings.FAMILY_TIMEZONE, problems)
    if problems:
        raise ImproperlyConfigured("; ".join(problems))
    return zone


def media_storage() -> MediaStorage:
    """The bucket alone, for code that runs without the bot's secrets, like the admin."""
    problems: list[str] = []
    storage = _media_storage(problems)
    if problems:
        raise ImproperlyConfigured("; ".join(problems))
    return storage


# Each reader returns a usable value or adds to `problems`, so one start reports every mistake.


def _owner(raw: str, problems: list[str]) -> int | None:
    if not raw:
        return None
    if not raw.isdigit():
        # A person's id is positive; a group's (negative) would let no one delete, silently.
        problems.append("FAMILY_BOT_OWNER_ID must be a person's Telegram user id, a positive number")
        return None
    return int(raw)


def _media_storage(problems: list[str]) -> MediaStorage:
    problems.extend(f"{name} is not set" for name in _STORAGE_SECRETS if not getattr(settings, name))
    return MediaStorage(
        bucket=settings.FAMILY_MEDIA_BUCKET,
        region=settings.FAMILY_MEDIA_REGION,
        access_key_id=settings.SPACES_ACCESS_KEY_ID,
        secret_access_key=settings.SPACES_SECRET_ACCESS_KEY,
    )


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


def _budget(raw: str, field: str, problems: list[str]) -> Decimal:
    try:
        budget = Decimal(raw)
    except (InvalidOperation, TypeError):
        budget = Decimal("NaN")
    if not budget.is_finite() or budget < 0:
        problems.append(f"{field} must be a number, 0 or more")
        return Decimal(0)
    return budget


def _routes(raw: Mapping[str, Mapping[str, str]], problems: list[str]) -> dict[Task, Route]:
    routes: dict[Task, Route] = {}
    for task in ROUTED_TASKS:
        route = raw.get(task.value)
        kind = ModelKind.SPEECH if task in SPEECH_TASKS else ModelKind.TEXT
        # Only a text model thinks, so only its route names an effort.
        needs = "a model and a budget_usd" if kind is ModelKind.SPEECH else "a model, an effort and a budget_usd"
        if route is None:
            problems.append(f"AI_ROUTES has no route for {task.value}")
        elif (
            not route.get("model") or "budget_usd" not in route or (kind is ModelKind.TEXT and not route.get("effort"))
        ):
            problems.append(f"AI_ROUTES[{task.value}] needs {needs}")
        elif route["model"] not in CATALOG:
            problems.append(f"AI_ROUTES[{task.value}] names {route['model']}, which is not in the catalog")
        elif CATALOG[route["model"]].kind is not kind:
            problems.append(f"AI_ROUTES[{task.value}] needs a {kind} model, and {route['model']} is not one")
        elif route.get("cache", _DEFAULT_CACHE_TTL) not in _CACHE_TTLS:
            problems.append(f"AI_ROUTES[{task.value}].cache must be one of {', '.join(_CACHE_TTLS)}")
        else:
            budget = _budget(route["budget_usd"], f"AI_ROUTES[{task.value}].budget_usd", problems)
            routes[task] = Route(
                model_id=route["model"],
                effort=route.get("effort", ""),
                monthly_budget_usd=budget,
                cache_ttl=route.get("cache", _DEFAULT_CACHE_TTL),
            )
    return routes


def _call_names(raw: object, problems: list[str]) -> frozenset[str]:
    if not isinstance(raw, list | tuple) or not raw or not all(isinstance(name, str) for name in raw):
        problems.append("FAMILY_BOT_CALL_NAMES must be a list of single words")
        return frozenset()
    names = frozenset(normalize_name(name) for name in raw)
    if not all(name.isalnum() for name in names):
        problems.append("FAMILY_BOT_CALL_NAMES must be a list of single words")
        return frozenset()
    return names


def _jokes(raw: Mapping[str, int], problems: list[str]) -> JokePolicy:
    try:
        policy = JokePolicy(**raw)
    except TypeError:
        problems.append(f"FAMILY_BOT_JOKES needs exactly: {', '.join(JokePolicy.__dataclass_fields__)}")
        return JokePolicy.never()
    if not policy.is_sane():
        problems.append("FAMILY_BOT_JOKES values must be whole numbers, 0 or more")
        return JokePolicy.never()
    return policy
