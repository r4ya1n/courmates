from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.active_message import reset_flow
from bot.keyboards.rent import profile_keyboard, rent_keyboard
from bot.texts.rent import PROFILE_TEXT, RENT_TEXT

router = Router()


@router.callback_query(F.data == "rent")
async def rent_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()

    if not isinstance(callback.message, Message):
        return

    await reset_flow(state, callback.message.message_id)
    await callback.message.edit_text(
        text=RENT_TEXT,
        reply_markup=rent_keyboard,
    )


@router.callback_query(F.data == "rent:profile")
async def profile_handler(callback: CallbackQuery) -> None:
    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(PROFILE_TEXT, reply_markup=profile_keyboard)
