from functools import cache
from pathlib import Path

_FOLDER = Path(__file__).parent


@cache
def load_prompt(name: str) -> str:
    """A prompt from this folder. The version is in the file name, so a change is a new file and easy to compare."""
    return (_FOLDER / f"{name}.md").read_text(encoding="utf-8")
