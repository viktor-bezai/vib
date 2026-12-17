from collections.abc import Sequence
from itertools import batched

from asgiref.sync import async_to_sync
from telegram import (
    Bot,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
    ReactionTypeEmoji,
    ReplyParameters,
)
from telegram.error import TelegramError

from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import DeliveryFailed, DownloadFailed, OutgoingMedia

# Telegram's album limit.
_ALBUM_SIZE = 10
# Photos and videos share one album; files only go with files.
_ALBUMS = ((MediaKind.PHOTO, MediaKind.VIDEO), (MediaKind.IMAGE_FILE,))
_INPUTS = {MediaKind.PHOTO: InputMediaPhoto, MediaKind.VIDEO: InputMediaVideo, MediaKind.IMAGE_FILE: InputMediaDocument}


class TelegramMessenger:
    """Adapter: the Messenger and FileSource ports on the bot's own Telegram client.

    Call it only from code that call_sync started: async_to_sync then runs each request on the bot's event loop.
    """

    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        reply = _reply(reply_to)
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

    def send_media(self, chat_id: int, media: Sequence[OutgoingMedia], reply_to: int | None = None) -> None:
        reply = _reply(reply_to)
        try:
            for kinds in _ALBUMS:
                for album in batched((item for item in media if item.kind in kinds), _ALBUM_SIZE):
                    self._send_album(chat_id, album, reply)
            # A round video cannot be in an album.
            for item in media:
                if item.kind is MediaKind.ROUND_VIDEO:
                    async_to_sync(self._bot.send_video_note)(
                        chat_id=chat_id, video_note=item.file_id, reply_parameters=reply
                    )
        except TelegramError as error:
            raise DeliveryFailed(str(error)) from error

    def _send_album(self, chat_id: int, album: tuple[OutgoingMedia, ...], reply: ReplyParameters | None) -> None:
        # An album needs two or more; one goes on its own, by the method of its type.
        if len(album) == 1:
            item = album[0]
            match item.kind:
                case MediaKind.PHOTO:
                    send, field = self._bot.send_photo, "photo"
                case MediaKind.VIDEO:
                    send, field = self._bot.send_video, "video"
                case _:
                    send, field = self._bot.send_document, "document"
            async_to_sync(send)(chat_id=chat_id, reply_parameters=reply, **{field: item.file_id})
            return
        inputs = [_INPUTS[item.kind](item.file_id) for item in album]
        async_to_sync(self._bot.send_media_group)(chat_id=chat_id, media=inputs, reply_parameters=reply)

    def download(self, file_id: str) -> bytes:
        try:
            file = async_to_sync(self._bot.get_file)(file_id)
            return bytes(async_to_sync(file.download_as_bytearray)())
        except TelegramError as error:
            raise DownloadFailed(str(error)) from error


def _reply(reply_to: int | None) -> ReplyParameters | None:
    return ReplyParameters(message_id=reply_to, allow_sending_without_reply=True) if reply_to else None
