from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

lend_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🔍 Поиск", callback_data="lend:search"),
            InlineKeyboardButton(
                text="📝 Моё объявление", callback_data="lend:listing"
            ),
        ],
        [
            InlineKeyboardButton(text="💬 Отклики", callback_data="lend:responses"),
            InlineKeyboardButton(text="👤 Профиль", callback_data="lend:profile"),
        ],
        [InlineKeyboardButton(text="← Назад", callback_data="back_to_start")],
    ]
)
