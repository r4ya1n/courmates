from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

start_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🚲 Хочу арендовать",
                callback_data="rent",
            )
        ],
        [
            InlineKeyboardButton(
                text="🔑 Хочу сдавать",
                callback_data="lend",
            )
        ],
    ]
)
