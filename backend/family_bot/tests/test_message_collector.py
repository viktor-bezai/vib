from datetime import UTC, datetime, timedelta

from django.test import TestCase

from family_bot.domain import IncomingMessage
from family_bot.models import ChatMessage, FamilyMember
from family_bot.services import MessageCollector

FAMILY_CHAT = -1001
SENT = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)


def _message(text: str = "Полина, завтра репетиция", chat_id: int = FAMILY_CHAT, **changes) -> IncomingMessage:
    fields = {"message_id": 7, "author_id": 42, "author_username": "Kid_Example", "sent_at": SENT, **changes}
    return IncomingMessage(chat_id=chat_id, text=text, **fields)


class MessageCollectorTests(TestCase):
    def setUp(self) -> None:
        self.collector = MessageCollector(family_chat_id=FAMILY_CHAT, clock=lambda: SENT)

    def test_another_chat_leaves_no_trace(self) -> None:
        self.assertIsNone(self.collector.record(_message(chat_id=-1009)))
        self.assertFalse(ChatMessage.objects.exists())

    def test_an_edit_is_analyzed_again(self) -> None:
        saved = self.collector.record(_message("репетиция в 6"))
        ChatMessage.objects.filter(pk=saved.pk).update(analyzed_at=SENT)

        self.collector.record(_message("репетиция в 7", edited_at=SENT))

        saved.refresh_from_db()
        self.assertEqual(saved.text, "репетиция в 7")
        self.assertIsNone(saved.analyzed_at)

    def test_the_same_message_twice_is_not_analyzed_again(self) -> None:
        saved = self.collector.record(_message())
        ChatMessage.objects.filter(pk=saved.pk).update(analyzed_at=SENT)

        self.collector.record(_message())

        saved.refresh_from_db()
        self.assertIsNotNone(saved.analyzed_at)

    def test_a_late_edit_of_a_deleted_message_is_not_saved_again(self) -> None:
        late_edit = _message(sent_at=SENT - timedelta(days=8), edited_at=SENT)

        self.assertIsNone(self.collector.record(late_edit))
        self.assertFalse(ChatMessage.objects.exists())

    def test_learns_a_members_telegram_id_from_their_username(self) -> None:
        kid = FamilyMember.objects.create(telegram_username="kid_example", display_name="Дочь")

        saved = self.collector.record(_message())

        kid.refresh_from_db()
        self.assertEqual(saved.author, kid)
        self.assertEqual(kid.telegram_user_id, 42)
