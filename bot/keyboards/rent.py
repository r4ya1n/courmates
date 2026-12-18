from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

rent_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔍 Поиск",
                callback_data="rent:search",
            ),
            InlineKeyboardButton(
                text="📝 Моя заявка",
                callback_data="rent:rental_request",
            ),
        ],
        [
            InlineKeyboardButton(
                text="💬 Отклики",
                callback_data="rent:responses",
            ),
            InlineKeyboardButton(
                text="👤 Профиль",
                callback_data="rent:profile",
            ),
        ],
        [
            InlineKeyboardButton(
                text="← Назад",
                callback_data="back_to_start",
            ),
        ],
    ]
)

profile_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="← Назад", callback_data="rent")]]
)
