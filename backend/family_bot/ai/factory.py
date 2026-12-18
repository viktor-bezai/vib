"""Builds the ModelRouter from BotConfig. The one place that knows which adapter serves which provider."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import cache

import anthropic
import openai

from family_bot.ai.catalog import CATALOG, ModelKind, ModelSpec
from family_bot.ai.ports import SpeechModel, Task, TextModel
from family_bot.ai.providers import AnthropicTextModel, OpenAISpeechModel
from family_bot.ai.router import ModelRouter
from family_bot.config import BotConfig, Route

# Registry: a new provider is one adapter and one entry here; services do not change.
ProviderBuilder = Callable[[ModelSpec, Route, BotConfig], TextModel]
SpeechProviderBuilder = Callable[[ModelSpec, BotConfig], SpeechModel]


@cache
def _anthropic_client(api_key: str) -> anthropic.Anthropic:
    """One client (and connection pool) for every task that runs on Anthropic."""
    return anthropic.Anthropic(api_key=api_key)


def _anthropic(spec: ModelSpec, route: Route, config: BotConfig) -> TextModel:
    return AnthropicTextModel(
        client=_anthropic_client(config.anthropic_api_key),
        model_id=spec.model_id,
        effort=route.effort,
        cache_ttl=route.cache_ttl,
    )


# EnvolPrep's limits for the same API: a 75 s clip took under 5 s, and the bot waits on the call.
_OPENAI_TIMEOUT = openai.Timeout(30, connect=5, write=15)


@cache
def _openai_client(api_key: str) -> openai.OpenAI:
    return openai.OpenAI(api_key=api_key, timeout=_OPENAI_TIMEOUT, max_retries=1)


def _openai_speech(spec: ModelSpec, config: BotConfig) -> SpeechModel:
    return OpenAISpeechModel(client=_openai_client(config.openai_api_key), model_id=spec.model_id)


_PROVIDERS: dict[str, ProviderBuilder] = {"anthropic": _anthropic}
_SPEECH_PROVIDERS: dict[str, SpeechProviderBuilder] = {"openai": _openai_speech}


def build_router(config: BotConfig) -> ModelRouter:
    budgets = {task: route.monthly_budget_usd for task, route in config.routes.items()}
    return ModelRouter(
        models=_text_models(config.routes, config), budgets=budgets, speech_models=_speech_models(config.routes, config)
    )


def build_eval_router(config: BotConfig, model_id: str | None = None, effort: str | None = None) -> ModelRouter:
    """The bot's routes, the text ones optionally all on one other model or effort, billed to the eval budget."""
    text_routes: dict[Task, Route] = {}
    for task, route in config.routes.items():
        if CATALOG[route.model_id].kind is ModelKind.TEXT:
            if model_id is not None:
                route = replace(route, model_id=model_id)
            if effort is not None:
                route = replace(route, effort=effort)
        text_routes[task] = route
    return ModelRouter(
        models=_text_models(text_routes, config),
        budgets={Task.EVAL: config.eval_budget_usd},
        bill_as=Task.EVAL,
        speech_models=_speech_models(config.routes, config),
    )


def _text_models(routes: Mapping[Task, Route], config: BotConfig) -> dict[Task, TextModel]:
    models: dict[Task, TextModel] = {}
    for task, route in routes.items():
        spec = CATALOG[route.model_id]
        if spec.kind is ModelKind.TEXT:
            models[task] = _PROVIDERS[spec.provider](spec, route, config)
    return models


def _speech_models(routes: Mapping[Task, Route], config: BotConfig) -> dict[Task, SpeechModel]:
    models: dict[Task, SpeechModel] = {}
    for task, route in routes.items():
        spec = CATALOG[route.model_id]
        if spec.kind is ModelKind.SPEECH:
            models[task] = _SPEECH_PROVIDERS[spec.provider](spec, config)
    return models
