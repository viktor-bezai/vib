import re
from collections.abc import Iterable

_WORD = re.compile(r"\w+")


def normalize_name(name: str) -> str:
    """How names are compared: case and ё do not matter."""
    return name.strip().casefold().replace("ё", "е")


def calls_by_name(text: str, names: Iterable[str]) -> bool:
    """True when the text uses one of the bot's names as a whole word ("бот, кто я?"), not inside another
    word ("работа"). `names` must already be normalized.
    """
    words = {normalize_name(word) for word in _WORD.findall(text)}
    return any(name in words for name in names)
