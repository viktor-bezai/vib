"""Builds the ModelRouter from BotConfig. The one place that knows which adapter serves which provider."""

from collections.abc import Callable
from dataclasses import replace
from functools import cache

import anthropic

from family_bot.ai.catalog import CATALOG, ModelSpec
from family_bot.ai.ports import Task, TextModel
from family_bot.ai.providers import AnthropicTextModel
from family_bot.ai.router import ModelRouter
from family_bot.config import BotConfig, Route

# Registry: a new provider is one adapter and one entry here; services do not change.
ProviderBuilder = Callable[[ModelSpec, Route, BotConfig], TextModel]


@cache
def _anthropic_client(api_key: str) -> anthropic.Anthropic:
    """One client (and connection pool) for every task that runs on Anthropic."""
    return anthropic.Anthropic(api_key=api_key)


def _anthropic(spec: ModelSpec, route: Route, config: BotConfig) -> TextModel:
    return AnthropicTextModel(
        client=_anthropic_client(config.anthropic_api_key), model_id=spec.model_id, effort=route.effort
    )


_PROVIDERS: dict[str, ProviderBuilder] = {"anthropic": _anthropic}


def build_router(config: BotConfig) -> ModelRouter:
    models: dict[Task, TextModel] = {}
    for task, route in config.routes.items():
        spec = CATALOG[route.model_id]
        models[task] = _PROVIDERS[spec.provider](spec, route, config)
    budgets = {task: route.monthly_budget_usd for task, route in config.routes.items()}
    return ModelRouter(models=models, budgets=budgets)


def build_eval_router(config: BotConfig, model_id: str | None = None, effort: str | None = None) -> ModelRouter:
    """The bot's routes, optionally all on one other model or effort, billed to the eval budget, not the bot's."""
    models: dict[Task, TextModel] = {}
    for task, route in config.routes.items():
        if model_id is not None:
            route = replace(route, model_id=model_id)
        if effort is not None:
            route = replace(route, effort=effort)
        spec = CATALOG[route.model_id]
        models[task] = _PROVIDERS[spec.provider](spec, route, config)
    return ModelRouter(models=models, budgets={Task.EVAL: config.eval_budget_usd}, bill_as=Task.EVAL)
