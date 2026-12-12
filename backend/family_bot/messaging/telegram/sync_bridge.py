from collections.abc import Callable
from typing import ParamSpec, TypeVar

from django.db import close_old_connections

from asgiref.sync import sync_to_async

P = ParamSpec("P")
R = TypeVar("R")


async def call_sync(func: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """Runs sync service code from the async bot, with a usable database connection.

    The bot is one long-running process, not a request, so Django never closes stale connections for it.
    """

    def run() -> R:
        close_old_connections()
        try:
            return func(*args, **kwargs)
        finally:
            close_old_connections()

    return await sync_to_async(run, thread_sensitive=True)()
