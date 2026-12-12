from datetime import UTC, datetime, timedelta

from django.test import TestCase

from family_bot.models import ChatMessage, Memory
from family_bot.services import delete_expired_messages

NOW = datetime(2026, 12, 12, 3, 0, tzinfo=UTC)


def _message(message_id: int, age: timedelta) -> ChatMessage:
    return ChatMessage.objects.create(
        chat_id=-1001, message_id=message_id, author_telegram_id=42, text="...", sent_at=NOW - age
    )


class RetentionTests(TestCase):
    def test_raw_chat_goes_after_7_days_and_what_was_learned_stays(self) -> None:
        old = _message(1, timedelta(days=7, minutes=1))
        recent = _message(2, timedelta(days=6, hours=23))
        fact = Memory.objects.create(kind=Memory.Kind.FACT, text="размер обуви 37", source_message=old)

        self.assertEqual(delete_expired_messages(NOW), 1)

        self.assertEqual(list(ChatMessage.objects.all()), [recent])
        fact.refresh_from_db()
        self.assertIsNone(fact.source_message)
