from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.keyboards.rent import rent_keyboard
from bot.texts.rent import RENT_TEXT

router = Router()


@router.callback_query(F.data == "rent")
async def rent_handler(callback: CallbackQuery):
    await callback.answer()

    if not isinstance(callback.message, Message):
        return

    await callback.message.edit_text(
        text=RENT_TEXT,
        reply_markup=rent_keyboard,
    )
