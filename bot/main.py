import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import BOT_TOKEN
from bot.django_setup import setup_django

setup_django()

from bot.handlers.rent import router as rent_router
from bot.handlers.start import router as start_router
from bot.middlewares.user import UserMiddleware


async def main():
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
        ),
    )
    dp = Dispatcher()

    dp.update.outer_middleware(UserMiddleware())

    dp.include_router(start_router)
    dp.include_router(rent_router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
