from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.active_message import send_screen
from bot.keyboards.start import start_keyboard
from bot.texts.start import START_TEXT

router = Router()


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
):
    await send_screen(message, state, START_TEXT, start_keyboard, step=None)


@router.callback_query(F.data == "back_to_start")
async def back_to_start_handler(callback: CallbackQuery):
    await callback.answer()

    if not isinstance(callback.message, Message):
        return

    await callback.message.edit_text(
        text=START_TEXT,
        reply_markup=start_keyboard,
    )


@router.callback_query(F.data == "lend")
async def lend_handler(callback: CallbackQuery):
    await callback.answer("Ты выбрал сдачу велосипеда")
