from datetime import UTC, datetime

from django.test import SimpleTestCase

from telegram import (
    Chat,
    Contact,
    Document,
    Location,
    Message,
    MessageEntity,
    MessageOriginChat,
    MessageOriginUser,
    PhotoSize,
    User,
    Venue,
    Video,
    VideoNote,
    Voice,
)

from family_bot.domain import FileKind
from family_bot.domain.media import MediaKind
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

    def test_a_bots_message_is_never_read_so_the_bots_own_photo_copy_is_not_kept_again(self) -> None:
        own_copy = Message(5, SENT, GROUP, from_user=BOT, photo=(PhotoSize("copy", "AQAD1", 1280, 850, 200_000),))

        self.assertIsNone(to_incoming(own_copy, BOT))

    def test_a_pdf_is_a_file_to_read(self) -> None:
        pdf = Document("doc", "d", mime_type="application/pdf", file_size=300_000)
        message = Message(message_id=5, date=SENT, chat=GROUP, from_user=DAD, document=pdf, caption="счёт")

        self.assertEqual(to_incoming(message, BOT).file.media_type, "application/pdf")

    def test_a_calendar_invite_is_a_file_to_read_even_sent_as_a_plain_file(self) -> None:
        for mime_type in ("text/calendar", "application/octet-stream"):
            invite = Document(file_id="ics_1", file_unique_id="u", file_name="Pizza day.ICS", mime_type=mime_type)

            file = to_incoming(_message("", document=invite), BOT).file

            self.assertEqual((file.kind, file.media_type), (FileKind.CALENDAR, "text/calendar"))

    def test_a_file_the_ai_cannot_read_is_left_out(self) -> None:
        archive = Document("doc", "d", mime_type="application/zip")
        message = Message(message_id=5, date=SENT, chat=GROUP, from_user=DAD, document=archive, caption="фото")

        self.assertIsNone(to_incoming(message, BOT).file)

    def test_voice_and_round_video_messages_are_recordings_to_hear(self) -> None:
        voice = Message(5, SENT, GROUP, from_user=DAD, voice=Voice("v", "v", duration=14, mime_type="audio/ogg"))
        note = Message(6, SENT, GROUP, from_user=DAD, video_note=VideoNote("n", "n", length=240, duration=9))

        for message, seconds in ((voice, 14), (note, 9)):
            file = to_incoming(message, BOT).file
            self.assertEqual((file.kind, file.duration_seconds), (FileKind.VOICE, seconds))

    def test_a_video_is_read_through_its_preview_and_kept_like_a_round_one(self) -> None:
        preview = PhotoSize("t", "t", width=320, height=180, file_size=9000)
        video = Video("v", "v", width=1280, height=720, duration=30, thumbnail=preview, file_size=8_000_000)
        note = VideoNote("n", "n", length=240, duration=9)

        file = to_incoming(Message(5, SENT, GROUP, from_user=DAD, video=video), BOT).file
        round_file = to_incoming(Message(6, SENT, GROUP, from_user=DAD, video_note=note), BOT).file

        self.assertEqual((file.kind, file.media_type, file.preview.file_id), (FileKind.VIDEO, "video/mp4", "t"))
        self.assertEqual((file.media_kind, round_file.media_kind), (MediaKind.VIDEO, MediaKind.ROUND_VIDEO))

    def test_an_image_sent_as_a_file_is_kept_as_a_file(self) -> None:
        # Telegram's ids are typed: a document id can be sent back only as a document, never as a photo.
        original = Document("d", "d", file_name="IMG_1.jpg", mime_type="image/jpeg", file_size=3_000_000)
        photo = PhotoSize("p", "p", width=1280, height=960, file_size=200_000)

        as_file = to_incoming(Message(5, SENT, GROUP, from_user=DAD, document=original), BOT).file
        as_photo = to_incoming(Message(6, SENT, GROUP, from_user=DAD, photo=[photo]), BOT).file

        self.assertEqual((as_file.media_kind, as_photo.media_kind), (MediaKind.IMAGE_FILE, MediaKind.PHOTO))


class ContactTests(SimpleTestCase):
    def test_a_shared_contact_and_a_reply_to_it_carry_its_name_and_number(self) -> None:
        card = Contact(phone_number="+1 519 555 0199", first_name="Coach", last_name="Olga")
        shared = Message(message_id=4, date=SENT, chat=GROUP, from_user=DAD, contact=card)
        reply = _message("бот, это номер тренера, запомни", reply_to_message=shared)

        self.assertEqual(to_incoming(shared, BOT).text, "Contact: Coach Olga, +1 519 555 0199")
        self.assertEqual(to_incoming(reply, BOT).replying_to_text, "Contact: Coach Olga, +1 519 555 0199")


class PlaceTests(SimpleTestCase):
    def test_a_shared_place_or_point_carries_its_address_and_map_link(self) -> None:
        point = Location(longitude=-81.249661, latitude=42.983262)
        venue = Venue(location=point, title="Canada Games Pool", address="1 Pool Rd, London")
        shared_venue = Message(message_id=4, date=SENT, chat=GROUP, from_user=DAD, venue=venue, location=point)
        shared_point = Message(message_id=6, date=SENT, chat=GROUP, from_user=DAD, location=point)

        self.assertEqual(
            to_incoming(shared_venue, BOT).text,
            "Place: Canada Games Pool, 1 Pool Rd, London (https://maps.google.com/?q=42.98326,-81.24966)",
        )
        self.assertEqual(
            to_incoming(shared_point, BOT).text,
            "Location: 42.98326, -81.24966 (https://maps.google.com/?q=42.98326,-81.24966)",
        )

    def test_a_live_location_is_left_out(self) -> None:
        moving = Location(longitude=-81.2, latitude=42.9, live_period=900)

        self.assertIsNone(
            to_incoming(Message(message_id=4, date=SENT, chat=GROUP, from_user=DAD, location=moving), BOT)
        )


class ForwardTests(SimpleTestCase):
    """A forward holds someone else's words: whoever wrote them is kept, and they never call the bot."""

    def test_a_forward_names_who_wrote_it(self) -> None:
        school = Chat(id=-2002, type=Chat.GROUP, title="Westdale PS parents")
        from_group = _message("Завтра жду всех в 9:00", forward_origin=MessageOriginChat(SENT, school, "Ms. Lee"))
        teacher = User(id=7, first_name="Anna", last_name="Lee", is_bot=False)
        from_person = _message("Завтра жду всех в 9:00", forward_origin=MessageOriginUser(SENT, teacher))

        self.assertEqual(to_incoming(from_group, BOT).forwarded_from, "Ms. Lee in Westdale PS parents")
        self.assertEqual(to_incoming(from_person, BOT).forwarded_from, "Anna Lee")
        self.assertIsNone(to_incoming(_message("Завтра в 9:00"), BOT).forwarded_from)

    def test_the_bots_name_or_tag_in_a_forward_does_not_call_it(self) -> None:
        origin = MessageOriginUser(SENT, DAD)
        by_name = _message("бот, напомни про пижамы", forward_origin=origin)
        tagged = _message(
            "@family_helper_bot привет",
            forward_origin=origin,
            entities=[MessageEntity(MessageEntity.MENTION, offset=0, length=18)],
        )

        voice = Message(5, SENT, GROUP, from_user=DAD, voice=Voice("v", "v", duration=4), forward_origin=origin)

        self.assertFalse(to_incoming(by_name, BOT, frozenset({"бот"})).addressed_to_bot)
        self.assertFalse(to_incoming(tagged, BOT).addressed_to_bot)
        self.assertFalse(to_incoming(voice, BOT).calls_by_voice("Бот, напомни про пижамы", frozenset({"бот"})))


class VoiceCallTests(SimpleTestCase):
    """A voice message that says the bot's name is answered at once, like a typed one."""

    NAMES = frozenset({"бот"})

    def _voice(self, **extra) -> Message:
        return Message(5, SENT, GROUP, from_user=DAD, voice=Voice("v", "v", duration=4), **extra)

    def test_the_name_said_in_a_voice_message_asks_the_bot(self) -> None:
        incoming = to_incoming(self._voice(), BOT, self.NAMES)

        self.assertFalse(incoming.wants_answer)
        self.assertTrue(incoming.calls_by_voice("Бот, во сколько у Лизы плавание?", self.NAMES))
        self.assertFalse(incoming.calls_by_voice("Опять работа до ночи", self.NAMES))

    def test_a_caption_edit_does_not_ask_again(self) -> None:
        incoming = to_incoming(self._voice(caption="плавание", edit_date=SENT), BOT, self.NAMES)

        self.assertFalse(incoming.calls_by_voice("Бот, во сколько плавание?", self.NAMES))
