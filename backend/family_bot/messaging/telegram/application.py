import logging
from datetime import time, timedelta

from django.utils import timezone

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from family_bot import heartbeat
from family_bot.ai.factory import build_router
from family_bot.config import BotConfig
from family_bot.domain.files import CALENDAR_MEDIA_TYPE
from family_bot.messaging.telegram.messenger import TelegramMessenger
from family_bot.messaging.telegram.sync_bridge import call_sync
from family_bot.messaging.telegram.updates import to_incoming
from family_bot.services import (
    Album,
    Assistant,
    BurstAnalyzer,
    ConfirmationWriter,
    FileReader,
    JokeTeller,
    MediaKeeper,
    MessageCollector,
    MorningBrief,
    ReminderSender,
    WhatsNew,
    delete_expired_messages,
)
from family_bot.storage.spaces import SpacesMediaStore

logger = logging.getLogger(__name__)

# Only what the bot handles; Telegram then does not send the rest at all.
ALLOWED_UPDATES = [Update.MESSAGE, Update.EDITED_MESSAGE]
CLEANUP_TIME = time(3, 0)
# The analyzer waits for 2 quiet minutes anyway, so checking every 30 s adds little delay.
ANALYZE_EVERY = timedelta(seconds=30)
HEARTBEAT_EVERY = timedelta(seconds=30)
REMIND_EVERY = timedelta(seconds=30)


class FamilyBot:
    """Wires Telegram to the services: messages to the collector (and the assistant when addressed to the bot) and
    the media keeper, timed jobs to the analyzer, jokes, reminders and cleanup.
    """

    def __init__(self, config: BotConfig) -> None:
        self._config = config
        # Set in build(): they use the application's bot.
        self._collector: MessageCollector
        self._assistant: Assistant
        self._keeper: MediaKeeper

    def build(self) -> Application:
        application = Application.builder().token(self._config.telegram_bot_token).build()
        router = build_router(self._config)
        messenger = TelegramMessenger(application.bot)
        files = FileReader(router=router, files=messenger, zone=self._config.timezone)
        self._collector = MessageCollector(family_chat_id=self._config.family_chat_id, file_reader=files)
        store = SpacesMediaStore(self._config.media_storage)
        self._keeper = MediaKeeper(files=messenger, store=store, zone=self._config.timezone)
        confirmations = ConfirmationWriter(
            router=router, family_chat_id=self._config.family_chat_id, zone=self._config.timezone
        )
        analyzer = BurstAnalyzer(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            confirmations=confirmations,
        )
        album = Album(
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            store=store,
            owner_user_id=self._config.owner_user_id,
        )
        jokes = JokeTeller(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            policy=self._config.jokes,
            album=album,
        )
        brief = MorningBrief(
            router=router, family_chat_id=self._config.family_chat_id, zone=self._config.timezone, album=album
        )
        reminders = ReminderSender(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            brief=brief,
        )
        # Every feature wired here is passed on, so the answers know all the bot can do and nothing more.
        features = (analyzer, jokes, reminders, brief, files, self._keeper, album)
        self._assistant = Assistant(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            features=features,
            album=album,
        )
        whats_new = WhatsNew(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            features=(self._assistant, *features),
        )
        # Which update types arrive is set once, in ALLOWED_UPDATES.
        application.add_handler(
            MessageHandler(
                filters.TEXT
                | filters.CAPTION
                | filters.PHOTO
                | filters.Document.IMAGE
                | filters.Document.PDF
                | filters.Document.MimeType(CALENDAR_MEDIA_TYPE)
                | filters.Document.FileExtension("ics")
                | filters.VOICE
                | filters.VIDEO_NOTE
                | filters.VIDEO
                | filters.CONTACT
                | filters.LOCATION
                | filters.VENUE,
                self._on_message,
            )
        )

        async def analyze(context: ContextTypes.DEFAULT_TYPE) -> None:
            # A joke comes only after its burst is read, so plans are saved first and never wait on humor.
            burst = await call_sync(analyzer.analyze_next_burst)
            if burst:
                await call_sync(jokes.consider, burst)

        async def retry_not_done(context: ContextTypes.DEFAULT_TYPE) -> None:
            queued = await call_sync(analyzer.queue_not_done)
            logger.info("Queued %d messages with refused actions to read again", queued)

        async def announce(context: ContextTypes.DEFAULT_TYPE) -> None:
            await call_sync(whats_new.announce)

        # Before the first analysis: a start most often follows a release, which may have fixed a refusal.
        application.job_queue.run_once(retry_not_done, when=0, name="retry-not-done")
        # A start most often follows a release, too, which may have taught the bot something new.
        application.job_queue.run_once(announce, when=0, name="announce")
        application.job_queue.run_repeating(analyze, interval=ANALYZE_EVERY, first=ANALYZE_EVERY, name="analyzer")

        async def remind(context: ContextTypes.DEFAULT_TYPE) -> None:
            # Booked on every tick, so a change of its time or items in the chat needs nothing more.
            await call_sync(brief.book)
            await call_sync(reminders.send_due)

        # first=0: reminders missed during a deploy go out right after the start.
        application.job_queue.run_repeating(remind, interval=REMIND_EVERY, first=0, name="reminders")
        # Its own job, so a slow AI call in the analyzer does not look like a frozen bot.
        application.job_queue.run_repeating(self._beat, interval=HEARTBEAT_EVERY, first=0, name="heartbeat")
        application.job_queue.run_daily(
            self._cleanup, time=CLEANUP_TIME.replace(tzinfo=self._config.timezone), name="cleanup"
        )
        return application

    async def _on_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        # context.bot.bot is the bot's own user (id and username), known once the application has started.
        incoming = to_incoming(update.effective_message, context.bot.bot, self._config.call_names)
        if incoming is None:
            return
        saved = await call_sync(self._collector.record, incoming)
        if saved is None:
            return
        logger.info("Saved message %s/%s", incoming.chat_id, incoming.message_id)
        try:
            if incoming.wants_answer or incoming.calls_by_voice(saved.file_text, self._config.call_names):
                await call_sync(self._assistant.answer, saved, incoming.replying_to_text)
        finally:
            # After the answer, as an upload takes a moment and someone may be waiting; but always, as a photo is
            # kept for good and must not depend on a reply.
            await call_sync(self._keeper.keep, incoming, saved)

    async def _beat(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        heartbeat.beat()

    async def _cleanup(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        deleted = await call_sync(delete_expired_messages, timezone.now())
        logger.info("Deleted %d expired messages", deleted)
        copied = await call_sync(self._keeper.copy_missing)
        logger.info("Copied %d kept photos and videos that failed before", copied)
