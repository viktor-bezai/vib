import logging
from datetime import time, timedelta

from django.utils import timezone

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from family_bot.ai.factory import build_router
from family_bot.config import BotConfig
from family_bot.messaging.telegram.messenger import TelegramMessenger
from family_bot.messaging.telegram.sync_bridge import call_sync
from family_bot.messaging.telegram.updates import to_incoming
from family_bot.services import Assistant, BurstAnalyzer, JokeTeller, MessageCollector, delete_expired_messages

logger = logging.getLogger(__name__)

# Only what the bot handles; Telegram then does not send the rest at all.
ALLOWED_UPDATES = [Update.MESSAGE, Update.EDITED_MESSAGE]
CLEANUP_TIME = time(3, 0)
# The analyzer waits for 2 quiet minutes anyway, so checking every 30 s adds little delay.
ANALYZE_EVERY = timedelta(seconds=30)


class FamilyBot:
    """Wires Telegram to the services: messages to the collector (and the assistant when addressed to the bot),
    timed jobs to the analyzer, jokes and cleanup.
    """

    def __init__(self, config: BotConfig) -> None:
        self._config = config
        self._collector = MessageCollector(family_chat_id=config.family_chat_id)

    def build(self) -> Application:
        application = Application.builder().token(self._config.telegram_bot_token).build()
        router = build_router(self._config)
        messenger = TelegramMessenger(application.bot)
        assistant = Assistant(
            router=router, messenger=messenger, family_chat_id=self._config.family_chat_id, zone=self._config.timezone
        )

        async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
            # context.bot.bot is the bot's own user (id and username), known once the application has started.
            incoming = to_incoming(update.effective_message, context.bot.bot)
            if incoming is None:
                return
            saved = await call_sync(self._collector.record, incoming)
            if saved is None:
                return
            logger.info("Saved message %s/%s", incoming.chat_id, incoming.message_id)
            # An edit does not ask again; the question was answered when it was first sent.
            if incoming.addressed_to_bot and incoming.edited_at is None:
                await call_sync(assistant.answer, saved)

        # Which update types arrive is set once, in ALLOWED_UPDATES.
        application.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, on_message))
        analyzer = BurstAnalyzer(
            router=router, messenger=messenger, family_chat_id=self._config.family_chat_id, zone=self._config.timezone
        )
        jokes = JokeTeller(
            router=router,
            messenger=messenger,
            family_chat_id=self._config.family_chat_id,
            zone=self._config.timezone,
            policy=self._config.jokes,
        )

        async def analyze(context: ContextTypes.DEFAULT_TYPE) -> None:
            # A joke comes only after its burst is read, so plans are saved first and never wait on humor.
            burst = await call_sync(analyzer.analyze_next_burst)
            if burst:
                await call_sync(jokes.consider, burst)

        application.job_queue.run_repeating(analyze, interval=ANALYZE_EVERY, name="analyzer")
        application.job_queue.run_daily(
            self._cleanup, time=CLEANUP_TIME.replace(tzinfo=self._config.timezone), name="cleanup"
        )
        return application

    async def _cleanup(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        deleted = await call_sync(delete_expired_messages, timezone.now())
        logger.info("Deleted %d expired messages", deleted)
