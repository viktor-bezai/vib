"""Models the bot may use, with their provider and prices, in USD."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from family_bot.ai.ports import TokenUsage

_MILLION = Decimal(1_000_000)
_MINUTE = Decimal(60)


class ModelKind(StrEnum):
    """What a model does, so each task gets a model that can do it."""

    TEXT = "text"
    SPEECH = "speech"


@dataclass(frozen=True)
class ModelSpec:
    """One model: who serves it and what it costs. Token prices are per million tokens."""

    model_id: str
    provider: str
    kind: ModelKind = ModelKind.TEXT
    input_price: Decimal = Decimal(0)
    output_price: Decimal = Decimal(0)
    cache_read_price: Decimal = Decimal(0)
    cache_write_price: Decimal = Decimal(0)
    # Per search, not per million tokens.
    web_search_price: Decimal = Decimal(0)
    # Per minute of audio.
    audio_minute_price: Decimal = Decimal(0)

    def cost(self, usage: TokenUsage) -> Decimal:
        """The USD cost of one call."""
        return (
            (
                usage.input_tokens * self.input_price
                + usage.output_tokens * self.output_price
                + usage.cache_read_tokens * self.cache_read_price
                + usage.cache_write_tokens * self.cache_write_price
            )
            / _MILLION
            + usage.web_searches * self.web_search_price
            + usage.audio_seconds * self.audio_minute_price / _MINUTE
        )


# Anthropic's web search costs $10 per 1,000 searches on every model.
_ANTHROPIC_SEARCH = Decimal("0.01")

# Checked 2026-12-12 (cache writes are 1.25x input). Haiku 5.5 costs more above 100K input tokens; our prompts
# stay far below that.
CATALOG: dict[str, ModelSpec] = {
    spec.model_id: spec
    for spec in (
        ModelSpec(
            model_id="claude-haiku-5-5",
            provider="anthropic",
            input_price=Decimal("0.10"),
            output_price=Decimal("0.50"),
            cache_read_price=Decimal("0.01"),
            cache_write_price=Decimal("0.125"),
            web_search_price=_ANTHROPIC_SEARCH,
        ),
        ModelSpec(
            model_id="claude-sonnet-5-5",
            provider="anthropic",
            input_price=Decimal("2.00"),
            output_price=Decimal("10.00"),
            cache_read_price=Decimal("0.10"),
            cache_write_price=Decimal("2.50"),
            web_search_price=_ANTHROPIC_SEARCH,
        ),
        ModelSpec(
            model_id="claude-opus-5-5",
            provider="anthropic",
            input_price=Decimal("4.00"),
            output_price=Decimal("20.00"),
            cache_read_price=Decimal("0.20"),
            cache_write_price=Decimal("5.00"),
            web_search_price=_ANTHROPIC_SEARCH,
        ),
        # OpenAI's recommended model for recorded speech (checked 2026-12-14); billed by the minute only.
        ModelSpec(
            model_id="gpt-transcribe",
            provider="openai",
            kind=ModelKind.SPEECH,
            audio_minute_price=Decimal("0.0045"),
        ),
    )
}
