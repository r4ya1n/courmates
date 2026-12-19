from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

lend_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔍 Поиск напарника", callback_data="lend:search"
            ),
            InlineKeyboardButton(text="🚲 Мой байк", callback_data="lend:listing"),
        ],
        [
            InlineKeyboardButton(text="💬 Отклики", callback_data="lend:responses"),
            InlineKeyboardButton(text="👤 Профиль", callback_data="lend:profile"),
        ],
        [InlineKeyboardButton(text="← Назад", callback_data="back_to_start")],
    ]
)

back_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="← Назад", callback_data="lend")]]
)
