"""Builds the ModelRouter from BotConfig. The one place that knows which adapter serves which provider."""

from collections.abc import Callable

import anthropic

from family_bot.ai.catalog import CATALOG, ModelSpec
from family_bot.ai.ports import Task, TextModel
from family_bot.ai.providers import AnthropicTextModel
from family_bot.ai.router import ModelRouter
from family_bot.config import BotConfig, Route

# Registry: a new provider is one adapter and one entry here; services do not change.
ProviderBuilder = Callable[[ModelSpec, Route, BotConfig], TextModel]


def _anthropic(spec: ModelSpec, route: Route, config: BotConfig) -> TextModel:
    client = anthropic.Anthropic(api_key=config.anthropic_api_key)
    return AnthropicTextModel(client=client, model_id=spec.model_id, effort=route.effort)


_PROVIDERS: dict[str, ProviderBuilder] = {"anthropic": _anthropic}


def build_router(config: BotConfig) -> ModelRouter:
    models: dict[Task, TextModel] = {}
    for task, route in config.routes.items():
        spec = CATALOG[route.model_id]
        models[task] = _PROVIDERS[spec.provider](spec, route, config)
    return ModelRouter(models=models, monthly_budget_usd=config.monthly_budget_usd)
