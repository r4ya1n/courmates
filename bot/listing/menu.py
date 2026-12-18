from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from . import screens

router = Router()


@router.callback_query(F.data == "lend:listing")
async def show_menu(callback: CallbackQuery, message: Message):
    await callback.answer()
    await screens.menu(message)
