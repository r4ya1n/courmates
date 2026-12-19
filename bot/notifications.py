import logging
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from asgiref.sync import sync_to_async
from rentals.choices import ResponseStatus
from rentals.models import Listing, ListingEvent, Response
from rentals.services.notifications import recipients
from users.models import User

from bot.keyboards.market import buttons
from bot.texts.market import contacts, request_card


async def deliver(
    bot: Bot, recipient: User, text: str, rows: list[tuple[str, str]]
) -> bool:
    if not recipient.telegram_id:
        return False
    try:
        await bot.send_message(
            recipient.telegram_id, text, reply_markup=buttons(*rows) if rows else None
        )
    except TelegramAPIError as error:
        logging.getLogger(__name__).warning(
            "Не удалось доставить уведомление (%s)", type(error).__name__
        )
        return False
    return True


async def notify_matches(bot: Bot, listing: Listing) -> None:
    for user, card in await sync_to_async(recipients)(listing):
        event, created = await ListingEvent.objects.aget_or_create(
            user=user, listing=listing, publication=listing.publication, kind="match"
        )
        if not created:
            continue
        distance = (
            "В вашем микрорайоне"
            if card.same
            else f"~{card.km:.1f} км".replace(".", ",")
        )
        text = (
            f"🔔 Найден подходящий велосипед!\n🚲 {escape(listing.bike_model)}\n"
            f"📍 {escape(listing.microdistrict.name)} · {distance}\n"
            f"💰 {listing.price_per_day} ₽/день\n"
            f"📅 Подходит {len(card.common)} из {len(card.required)} дней"
        )
        if not await deliver(
            bot, user, text, [("👀 Посмотреть объявление", "open:" + card.key)]
        ):
            await event.adelete()


async def notify_response(bot: Bot, item: Response) -> None:
    if item.status == ResponseStatus.PENDING:
        await deliver(
            bot,
            item.listing.owner,
            "📥 Новый отклик!\n" + request_card(item.rental_request),
            [],
        )
    elif item.status == ResponseStatus.ACCEPTED:
        text, rows = contacts(item, "rent")
        await deliver(
            bot,
            item.rental_request.author,
            "🤝 Отклик принят!\n🚲 " + escape(item.listing.bike_model) + text,
            rows,
        )
