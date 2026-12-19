import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.fsm.middleware import FSMContextMiddleware
from aiogram.types import Message, TelegramObject, Update

from bot.listing.states import CreateListing


class ListingAlbumMiddleware(BaseMiddleware):
    def __init__(self, fsm: FSMContextMiddleware) -> None:
        self.fsm = fsm
        self.albums: dict[tuple[int, str], list[Message]] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        message = event.message if isinstance(event, Update) else None
        if (
            not message
            or not message.media_group_id
            or message.chat.type != ChatType.PRIVATE
        ):
            return await handler(event, data)

        key = (message.chat.id, message.media_group_id)
        state = self.fsm.resolve_event_context(data["bot"], data)
        if state is None or await state.get_state() != CreateListing.photos.state:
            return await handler(event, data)

        if key in self.albums:
            self.albums[key].append(message)
            return None

        album = [message]
        self.albums[key] = album

        async def collect_album() -> list[Message]:
            # Telegram присылает части альбома отдельно, без признака последней.
            await asyncio.sleep(0.6)
            self.albums.pop(key)
            return sorted(album, key=lambda item: item.message_id)

        data["collect_album"] = collect_album
        try:
            return await handler(event, data)
        finally:
            # После pop под тем же ключом уже может собираться следующая группа.
            if self.albums.get(key) is album:
                del self.albums[key]
