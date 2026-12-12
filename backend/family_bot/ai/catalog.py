"""Models the bot may use, with their provider and prices. Prices are per million tokens, in USD."""

from dataclasses import dataclass
from decimal import Decimal

from family_bot.ai.ports import TokenUsage

_MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class ModelSpec:
    """One model: who serves it and what it costs."""

    model_id: str
    provider: str
    input_price: Decimal
    output_price: Decimal
    cache_read_price: Decimal
    cache_write_price: Decimal

    def cost(self, usage: TokenUsage) -> Decimal:
        """The USD cost of one call."""
        return (
            usage.input_tokens * self.input_price
            + usage.output_tokens * self.output_price
            + usage.cache_read_tokens * self.cache_read_price
            + usage.cache_write_tokens * self.cache_write_price
        ) / _MILLION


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
        ),
        ModelSpec(
            model_id="claude-sonnet-5-5",
            provider="anthropic",
            input_price=Decimal("2.00"),
            output_price=Decimal("10.00"),
            cache_read_price=Decimal("0.10"),
            cache_write_price=Decimal("2.50"),
        ),
        ModelSpec(
            model_id="claude-opus-5-5",
            provider="anthropic",
            input_price=Decimal("4.00"),
            output_price=Decimal("20.00"),
            cache_read_price=Decimal("0.20"),
            cache_write_price=Decimal("5.00"),
        ),
    )
}
