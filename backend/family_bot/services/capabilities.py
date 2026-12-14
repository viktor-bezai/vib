from collections.abc import Iterable
from typing import Protocol


class Feature(Protocol):
    """A part of the running bot that does something for the family, and says what in its own words.

    The answer prompt gets the list from the features that are wired in, so the bot never claims, or denies,
    an ability by a list kept by hand.
    """

    @property
    def capabilities(self) -> tuple[str, ...]: ...


def all_capabilities(features: Iterable[Feature]) -> tuple[str, ...]:
    """Everything the features can do, each said once, in their order."""
    return tuple(dict.fromkeys(capability for feature in features for capability in feature.capabilities))
