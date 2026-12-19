from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from aiogram.types import Chat, Message, Update

from bot.listing.states import CreateListing
from bot.middlewares.album import ListingAlbumMiddleware


def album_update(message_id: int) -> Update:
    message = Message(
        message_id=message_id,
        date=1,
        chat=Chat(id=42, type="private"),
        media_group_id="album",
    )
    return Update(update_id=message_id, message=message)


class AlbumTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        fsm = Mock()
        self.state = fsm.resolve_event_context.return_value
        self.state.get_state = AsyncMock(return_value=CreateListing.photos.state)
        self.middleware = ListingAlbumMiddleware(fsm)
        self.data = {"bot": Mock()}

    async def test_one_handler_receives_sorted_messages(self) -> None:
        second_handler = AsyncMock()

        async def handler(event, data):
            await self.middleware(second_handler, album_update(1), self.data.copy())
            return await data["collect_album"]()

        with patch("bot.middlewares.album.asyncio.sleep", new_callable=AsyncMock):
            album = await self.middleware(handler, album_update(2), self.data)

        self.assertEqual([item.message_id for item in album], [1, 2])
        second_handler.assert_not_awaited()
        self.assertFalse(self.middleware.albums)

    async def test_handler_failure_releases_buffer(self) -> None:
        handler = AsyncMock(side_effect=RuntimeError)
        with self.assertRaises(RuntimeError):
            await self.middleware(handler, album_update(1), self.data)
        self.assertFalse(self.middleware.albums)

    async def test_other_steps_bypass_collection(self) -> None:
        self.state.get_state.return_value = CreateListing.description.state
        handler = AsyncMock()
        event = album_update(1)
        await self.middleware(handler, event, self.data)
        handler.assert_awaited_once_with(event, self.data)
        self.assertNotIn("collect_album", self.data)
        self.assertFalse(self.middleware.albums)
