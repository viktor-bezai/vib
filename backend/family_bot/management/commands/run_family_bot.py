import logging

from django.core.management.base import BaseCommand

from family_bot import heartbeat
from family_bot.config import BotConfig
from family_bot.messaging.telegram import ALLOWED_UPDATES, FamilyBot

logger = logging.getLogger("family_bot")


class Command(BaseCommand):
    help = "Runs the family Telegram bot (long polling). Only one copy may run per bot token."

    def handle(self, *args, **options) -> None:
        heartbeat.clear()
        config = BotConfig.from_settings()
        logger.info("Family bot is polling for chat %s", config.family_chat_id)
        # Missed messages wait at Telegram for 24 hours, so a restart reads them instead of dropping them.
        FamilyBot(config).build().run_polling(allowed_updates=ALLOWED_UPDATES, drop_pending_updates=False)
