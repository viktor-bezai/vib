import logging
from datetime import time

from django.utils import timezone

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from family_bot.config import BotConfig
from family_bot.messaging.telegram.sync_bridge import call_sync
from family_bot.messaging.telegram.updates import to_incoming
from family_bot.services import MessageCollector, delete_expired_messages

logger = logging.getLogger(__name__)

# Only what the bot handles; Telegram then does not send the rest at all.
ALLOWED_UPDATES = [Update.MESSAGE, Update.EDITED_MESSAGE]
CLEANUP_TIME = time(3, 0)


class FamilyBot:
    """Wires Telegram to the services: incoming messages to the collector, scheduled jobs to their services."""

    def __init__(self, config: BotConfig) -> None:
        self._config = config
        self._collector = MessageCollector(family_chat_id=config.family_chat_id)

    def build(self) -> Application:
        application = Application.builder().token(self._config.telegram_bot_token).build()
        application.add_handler(
            MessageHandler(
                (filters.UpdateType.MESSAGE | filters.UpdateType.EDITED_MESSAGE) & (filters.TEXT | filters.CAPTION),
                self._on_message,
            )
        )
        application.job_queue.run_daily(
            self._cleanup, time=CLEANUP_TIME.replace(tzinfo=self._config.timezone), name="cleanup"
        )
        return application

    async def _on_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        incoming = to_incoming(update.effective_message)
        if incoming is None:
            return
        saved = await call_sync(self._collector.record, incoming)
        if saved is not None:
            logger.info("Saved message %s/%s", incoming.chat_id, incoming.message_id)

    async def _cleanup(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        deleted = await call_sync(delete_expired_messages, timezone.now())
        logger.info("Deleted %d expired messages", deleted)
