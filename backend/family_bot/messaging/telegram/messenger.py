import html
from collections.abc import Sequence
from itertools import batched

from asgiref.sync import async_to_sync
from telegram import (
    Bot,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
    LinkPreviewOptions,
    Message,
    ReactionTypeEmoji,
    ReplyParameters,
)
from telegram.constants import ParseMode
from telegram.error import TelegramError

from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import DeliveryFailed, DownloadFailed, OutgoingMedia, Pointed, PointTarget

# A supergroup's id is -100 and its own id; only its messages have links (t.me/c/<own id>/<message id>).
_SUPERGROUP_PREFIX = "-100"
# Telegram's album limit.
_ALBUM_SIZE = 10
# Photos and videos share one album; files (images sent as files, PDFs) only go with files.
_ALBUMS = ((MediaKind.PHOTO, MediaKind.VIDEO), (MediaKind.IMAGE_FILE, MediaKind.PDF))
_INPUTS = {
    MediaKind.PHOTO: InputMediaPhoto,
    MediaKind.VIDEO: InputMediaVideo,
    MediaKind.IMAGE_FILE: InputMediaDocument,
    MediaKind.PDF: InputMediaDocument,
}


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

    def send_media(self, chat_id: int, media: Sequence[OutgoingMedia], reply_to: int | None = None) -> list[int]:
        reply = _reply(reply_to)
        sent: list[Message] = []
        try:
            for kinds in _ALBUMS:
                for album in batched((item for item in media if item.kind in kinds), _ALBUM_SIZE):
                    sent.extend(self._send_album(chat_id, album, reply))
            # A round video cannot be in an album.
            for item in media:
                if item.kind is MediaKind.ROUND_VIDEO:
                    sent.append(
                        async_to_sync(self._bot.send_video_note)(
                            chat_id=chat_id, video_note=item.file_id, reply_parameters=reply
                        )
                    )
        except TelegramError as error:
            raise DeliveryFailed(str(error)) from error
        return [message.message_id for message in sent]

    def point(self, chat_id: int, text: str, targets: Sequence[PointTarget], reply_to: int | None = None) -> Pointed:
        try:
            if len(targets) == 1:
                return self._reply_on(chat_id, text, targets[0].message_id)
            base = _link_base(chat_id)
            if base is None:
                return Pointed(message_id=None, unreachable=tuple(target.message_id for target in targets))
            links = " · ".join(
                f'<a href="{base}/{target.message_id}">{html.escape(target.label)}</a>' for target in targets
            )
            message = async_to_sync(self._bot.send_message)(
                chat_id=chat_id,
                text=f"{html.escape(text)}\n{links}",
                parse_mode=ParseMode.HTML,
                reply_parameters=_reply(reply_to),
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
        except TelegramError as error:
            raise DeliveryFailed(str(error)) from error
        return Pointed(message_id=message.message_id, unreachable=())

    def _reply_on(self, chat_id: int, text: str, message_id: int) -> Pointed:
        message = async_to_sync(self._bot.send_message)(chat_id=chat_id, text=text, reply_parameters=_reply(message_id))
        # A deleted target does not fail the send: Telegram sends a plain message, with nothing it replies to.
        gone = () if message.reply_to_message is not None else (message_id,)
        return Pointed(message_id=message.message_id, unreachable=gone)

    def _send_album(
        self, chat_id: int, album: tuple[OutgoingMedia, ...], reply: ReplyParameters | None
    ) -> Sequence[Message]:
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
            return [
                async_to_sync(send)(
                    chat_id=chat_id, reply_parameters=reply, caption=item.caption, **{field: item.file_id}
                )
            ]
        inputs = [_INPUTS[item.kind](item.file_id, caption=item.caption) for item in album]
        return async_to_sync(self._bot.send_media_group)(chat_id=chat_id, media=inputs, reply_parameters=reply)

    def download(self, file_id: str) -> bytes:
        try:
            file = async_to_sync(self._bot.get_file)(file_id)
            return bytes(async_to_sync(file.download_as_bytearray)())
        except TelegramError as error:
            raise DownloadFailed(str(error)) from error


def _reply(reply_to: int | None) -> ReplyParameters | None:
    return ReplyParameters(message_id=reply_to, allow_sending_without_reply=True) if reply_to else None


def _link_base(chat_id: int) -> str | None:
    """Where links to the chat's messages start, for members only; None for a chat whose messages have none."""
    own_id = str(chat_id)
    return (
        f"https://t.me/c/{own_id.removeprefix(_SUPERGROUP_PREFIX)}" if own_id.startswith(_SUPERGROUP_PREFIX) else None
    )
