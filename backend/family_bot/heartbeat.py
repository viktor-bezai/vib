"""The bot's liveness, as the time of a file: the bot touches it, the container healthcheck reads it.

Plain Python with no Django import, so the healthcheck (`python -m family_bot.heartbeat`) starts fast and small.
"""

import sys
import time
from pathlib import Path

HEARTBEAT_FILE = Path("/tmp/family-bot-heartbeat")
# Four missed beats (the bot beats every 30 s) mean the bot is frozen, not just busy.
MAX_AGE_SECONDS = 120


def beat() -> None:
    HEARTBEAT_FILE.touch()


def clear() -> None:
    """At start: a restarted container keeps its files, and an old beat must not vouch for a new process."""
    HEARTBEAT_FILE.unlink(missing_ok=True)


def is_alive() -> bool:
    try:
        return time.time() - HEARTBEAT_FILE.stat().st_mtime < MAX_AGE_SECONDS
    except FileNotFoundError:
        return False


if __name__ == "__main__":
    sys.exit(0 if is_alive() else 1)
