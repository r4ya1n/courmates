from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from asgiref.sync import sync_to_async
from rentals.choices import ListingStatus
from rentals.models import Listing
from rentals.services.listing import get_listing
from users.models import User

from . import keyboards, texts


async def menu(message: Message, user: User) -> None:
    listing = await sync_to_async(get_listing)(user=user)
    await render_menu(message, listing)


async def render_menu(message: Message, listing: Listing | None) -> None:
    status = ListingStatus(listing.status) if listing else None
    try:
        await message.edit_text(texts.menu(listing), reply_markup=keyboards.menu(status))
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise
