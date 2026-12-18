from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.keyboards.lend import lend_keyboard
from bot.texts.lend import IN_DEVELOPMENT, LEND_TEXT

router = Router()


@router.callback_query(F.data == "lend")
async def lend_handler(callback: CallbackQuery):
    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(LEND_TEXT, reply_markup=lend_keyboard)


@router.callback_query(F.data.in_({"lend:search", "lend:responses", "lend:profile"}))
async def section_in_development(callback: CallbackQuery):
    await callback.answer(IN_DEVELOPMENT)
