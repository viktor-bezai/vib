from datetime import UTC, datetime

from django.test import SimpleTestCase

from telegram import Chat, Document, Message, MessageEntity, PhotoSize, User

from family_bot.messaging.telegram.updates import to_incoming

BOT = User(id=900, first_name="Helper", is_bot=True, username="family_helper_bot")
DAD = User(id=1, first_name="Dad", is_bot=False, username="dad")
GROUP = Chat(id=-1001, type=Chat.SUPERGROUP)
SENT = datetime(2026, 12, 10, 20, 0, tzinfo=UTC)


def _message(text: str, chat: Chat = GROUP, **extra) -> Message:
    return Message(message_id=5, date=SENT, chat=chat, from_user=DAD, text=text, **extra)


class AddressedToBotTests(SimpleTestCase):
    """Only these get an instant answer; everything else waits for the burst."""

    def test_a_tag_or_a_reply_to_the_bot_is_addressed_to_it(self) -> None:
        tagged = _message(
            "@Family_Helper_Bot когда репетиция?", entities=[MessageEntity(MessageEntity.MENTION, offset=0, length=18)]
        )
        bots_message = Message(message_id=4, date=SENT, chat=GROUP, from_user=BOT, text="Запомнил правило")
        reply = _message("а почему?", reply_to_message=bots_message)

        # A text mention: a tag by name, for a bot without a username in the text.
        named = _message("Helper, когда?", entities=[MessageEntity(MessageEntity.TEXT_MENTION, 0, 6, user=BOT)])

        self.assertTrue(to_incoming(tagged, BOT).addressed_to_bot)
        self.assertTrue(to_incoming(reply, BOT).addressed_to_bot)
        self.assertTrue(to_incoming(named, BOT).addressed_to_bot)
        self.assertEqual(to_incoming(reply, BOT).replying_to_text, "Запомнил правило")

    def test_an_edited_question_is_not_answered_again(self) -> None:
        edited = _message(
            "@family_helper_bot когда?", entities=[MessageEntity(MessageEntity.MENTION, 0, 18)], edit_date=SENT
        )

        incoming = to_incoming(edited, BOT)

        self.assertTrue(incoming.addressed_to_bot)
        self.assertFalse(incoming.wants_answer)

    def test_calling_the_bot_by_name_works_like_a_tag(self) -> None:
        names = frozenset({"бот"})

        self.assertTrue(to_incoming(_message("Бот, кто я и где я?"), BOT, names).addressed_to_bot)
        self.assertTrue(to_incoming(_message("а что скажет БОТ?"), BOT, names).addressed_to_bot)
        # Inside another word it is not the bot's name.
        self.assertFalse(to_incoming(_message("опять работа до ночи"), BOT, names).addressed_to_bot)

    def test_family_chat_and_other_tags_are_not(self) -> None:
        other_tag = _message("@dad купи хлеб", entities=[MessageEntity(MessageEntity.MENTION, offset=0, length=4)])

        self.assertFalse(to_incoming(_message("завтра репетиция"), BOT).addressed_to_bot)
        self.assertFalse(to_incoming(other_tag, BOT).addressed_to_bot)


class FileTests(SimpleTestCase):
    def test_a_picture_without_a_caption_is_kept_at_its_largest_size(self) -> None:
        sizes = (
            PhotoSize("small", "s", width=90, height=60, file_size=2_000),
            PhotoSize("large", "l", width=1280, height=850, file_size=200_000),
        )
        message = Message(message_id=5, date=SENT, chat=GROUP, from_user=DAD, photo=sizes)

        incoming = to_incoming(message, BOT)

        self.assertEqual((incoming.text, incoming.file.file_id), ("", "large"))

    def test_a_pdf_is_a_file_to_read(self) -> None:
        pdf = Document("doc", "d", mime_type="application/pdf", file_size=300_000)
        message = Message(message_id=5, date=SENT, chat=GROUP, from_user=DAD, document=pdf, caption="счёт")

        self.assertEqual(to_incoming(message, BOT).file.media_type, "application/pdf")

    def test_a_file_the_ai_cannot_read_is_left_out(self) -> None:
        archive = Document("doc", "d", mime_type="application/zip")
        message = Message(message_id=5, date=SENT, chat=GROUP, from_user=DAD, document=archive, caption="фото")

        self.assertIsNone(to_incoming(message, BOT).file)
