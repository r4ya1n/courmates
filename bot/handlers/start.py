from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from bot.keyboards.start import start_keyboard
from bot.texts.start import START_TEXT

router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(
        text=START_TEXT,
        reply_markup=start_keyboard,
    )


@router.callback_query(F.data == "rent")
async def rent_handler(callback: CallbackQuery):
    await callback.answer("Ты выбрал аренду велосипеда")


@router.callback_query(F.data == "lend")
async def lend_handler(callback: CallbackQuery):
    await callback.answer("Ты выбрал сдачу велосипеда")
