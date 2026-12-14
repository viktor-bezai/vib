from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from django.test import TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.announcements import Announcement
from family_bot.models import AnnouncedCapability, ChatMessage
from family_bot.services import WhatsNew
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

FAMILY_CHAT = -1001
NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
OLD = "keep a shopping list"
NEW = "draw birthday cards"


@dataclass(frozen=True)
class _Feature:
    capabilities: tuple[str, ...]


class WhatsNewTests(TestCase):
    def setUp(self) -> None:
        AnnouncedCapability.objects.create(text=OLD)
        self.model = FakeTextModel(
            Announcement(text="Теперь рисую открытки. Попросите: «бот, нарисуй»."), TokenUsage(500, 80)
        )
        router = ModelRouter({Task.ANNOUNCE: self.model}, {Task.ANNOUNCE: Decimal("1")}, lambda: NOW)
        self.messenger = FakeMessenger()
        self.whats_new = WhatsNew(router, self.messenger, FAMILY_CHAT, (_Feature((OLD, NEW)),), clock=lambda: NOW)

    def test_a_new_ability_is_told_once(self) -> None:
        self.whats_new.announce()
        self.whats_new.announce()

        self.assertEqual(
            self.messenger.sent, [(FAMILY_CHAT, "Теперь рисую открытки. Попросите: «бот, нарисуй».", None)]
        )
        new_part = self.model.requests[0].user.split("## What you could already do")[0]
        self.assertIn(NEW, new_part)
        self.assertNotIn(OLD, new_part)
        # Kept like an answer, so "а как?" right after it can be understood.
        self.assertTrue(ChatMessage.objects.get().from_bot)

    def test_a_reworded_ability_is_not_announced(self) -> None:
        self.model.answer = Announcement(text=None)

        self.whats_new.announce()
        self.whats_new.announce()

        self.assertEqual((self.messenger.sent, self.model.calls), ([], 1))

    def test_a_failed_announcement_is_tried_again_at_the_next_start(self) -> None:
        self.model.fail_with = ProviderUnavailable("busy")
        self.whats_new.announce()
        self.model.fail_with = None

        self.whats_new.announce()

        self.assertEqual(len(self.messenger.sent), 1)
