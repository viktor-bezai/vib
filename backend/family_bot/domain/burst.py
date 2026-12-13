"""Which messages form a burst. Family chat comes in bursts, so the AI reads one when the chat goes quiet."""

from datetime import datetime, timedelta

QUIET_PERIOD = timedelta(minutes=2)
# A long burst (after a day offline) is read in parts, so one call never grows past a cheap size.
MAX_BURST_MESSAGES = 40
# Already-read messages sent before the burst, so "5" can be read as an answer to "what time?", and
# "добавь, что я просил" can reach a request a few exchanges back.
CONTEXT_MESSAGES = 20


def is_quiet(last_activity: datetime | None, now: datetime) -> bool:
    return last_activity is None or now - last_activity >= QUIET_PERIOD
