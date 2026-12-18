from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.active_message import send_screen
from bot.keyboards.lend import back_keyboard, lend_keyboard
from bot.texts.lend import IN_DEVELOPMENT, LEND_TEXT

router = Router()


@router.callback_query(F.data == "lend")
async def lend_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    message = callback.message
    if not isinstance(message, Message):
        return
    if message.photo:
        await send_screen(message, state, LEND_TEXT, lend_keyboard, step=None)
    else:
        await message.edit_text(LEND_TEXT, reply_markup=lend_keyboard)


@router.callback_query(F.data.in_({"lend:search", "lend:responses", "lend:profile"}))
async def section_in_development(callback: CallbackQuery):
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(IN_DEVELOPMENT, reply_markup=back_keyboard)
