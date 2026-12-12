from asgiref.sync import async_to_sync
from telegram import Bot, ReactionTypeEmoji, ReplyParameters
from telegram.error import TelegramError

from family_bot.messaging.ports import DeliveryFailed, DownloadFailed


class TelegramMessenger:
    """Adapter: the Messenger and FileSource ports on the bot's own Telegram client.

    Call it only from code that call_sync started: async_to_sync then runs each request on the bot's event loop.
    """

    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        reply = ReplyParameters(message_id=reply_to, allow_sending_without_reply=True) if reply_to else None
        try:
            message = async_to_sync(self._bot.send_message)(chat_id=chat_id, text=text, reply_parameters=reply)
        except TelegramError as error:
            raise DeliveryFailed(str(error)) from error
        return message.message_id

    def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        try:
            async_to_sync(self._bot.set_message_reaction)(
                chat_id=chat_id, message_id=message_id, reaction=[ReactionTypeEmoji(emoji)]
            )
        except TelegramError as error:
            raise DeliveryFailed(str(error)) from error

    def download(self, file_id: str) -> bytes:
        try:
            file = async_to_sync(self._bot.get_file)(file_id)
            return bytes(async_to_sync(file.download_as_bytearray)())
        except TelegramError as error:
            raise DownloadFailed(str(error)) from error
