import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from django.test import SimpleTestCase

from family_bot import heartbeat


class HeartbeatTests(SimpleTestCase):
    """The container healthcheck: a frozen bot must fail it, or the deploy keeps a dead bot."""

    def test_a_fresh_beat_is_alive_and_a_stale_or_missing_one_is_not(self) -> None:
        with TemporaryDirectory() as folder, mock.patch.object(heartbeat, "HEARTBEAT_FILE", Path(folder) / "beat"):
            self.assertFalse(heartbeat.is_alive())

            heartbeat.beat()
            self.assertTrue(heartbeat.is_alive())

            stale = time.time() - heartbeat.MAX_AGE_SECONDS - 1
            os.utime(heartbeat.HEARTBEAT_FILE, (stale, stale))
            self.assertFalse(heartbeat.is_alive())

            heartbeat.beat()
            heartbeat.clear()
            self.assertFalse(heartbeat.is_alive())
