from functools import cache
from pathlib import Path

_FOLDER = Path(__file__).parent


@cache
def load_prompt(name: str) -> str:
    """A prompt from this folder. The version is in the file name, so a change is a new file and easy to compare."""
    return (_FOLDER / f"{name}.md").read_text(encoding="utf-8")


def with_voice(name: str) -> str:
    """A prompt for a task whose words the family reads, after the bot's one shared voice (voice_v1.md)."""
    return load_prompt("voice_v1") + "\n\n" + load_prompt(name)
