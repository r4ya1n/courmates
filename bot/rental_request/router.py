from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from . import create, menu


async def callback_message(callback: CallbackQuery):
    if isinstance(callback.message, Message):
        return {"message": callback.message}
    await callback.answer()
    return False


router = Router()
router.callback_query.filter(F.data.startswith("rent:rental_request"), callback_message)
router.include_routers(menu.router, create.router)
