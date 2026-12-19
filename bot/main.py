import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.fsm.storage.memory import SimpleEventIsolation

from bot.active_message import is_active_message
from bot.config import BOT_TOKEN
from bot.django_setup import setup_django

# Обработчики импортируют модели, поэтому сначала инициализируем Django.
setup_django()

from bot.handlers.lend import router as lend_router
from bot.handlers.rent import router as rent_router
from bot.handlers.responses import router as responses_router
from bot.handlers.search import router as search_router
from bot.handlers.start import router as start_router
from bot.listing.router import router as listing_router
from bot.middlewares.album import ListingAlbumMiddleware
from bot.middlewares.user import UserMiddleware
from bot.phone import router as phone_router
from bot.rental_request.router import router as rental_request_router


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(events_isolation=SimpleEventIsolation(), disable_fsm=True)

    # Части альбома должны попасть в буфер до блокировки FSM по пользователю.
    dp.update.outer_middleware(ListingAlbumMiddleware(dp.fsm))
    dp.update.outer_middleware(dp.fsm)

    dp.message.filter(F.chat.type == ChatType.PRIVATE)
    dp.callback_query.filter(F.message.chat.type == ChatType.PRIVATE, is_active_message)

    dp.update.outer_middleware(UserMiddleware())

    dp.include_router(start_router)
    dp.include_router(phone_router)
    dp.include_router(rent_router)
    dp.include_router(search_router)
    dp.include_router(responses_router)
    dp.include_router(lend_router)
    dp.include_router(rental_request_router)
    dp.include_router(listing_router)

    return dp


async def main() -> None:
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
        ),
    )
    dp = build_dispatcher()
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
