from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from rentals.choices import ListingStatus


def menu(status: ListingStatus | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status is None:
        builder.button(text="➕ Создать объявление", callback_data="lend:listing:create")
    else:
        builder.button(text="✏️ Редактировать", callback_data="lend:listing:edit")
        builder.button(text="🔄 Заполнить заново", callback_data="lend:listing:refill")
        if status == ListingStatus.ACTIVE:
            builder.button(text="⏸ Приостановить", callback_data="lend:listing:pause")
        else:
            builder.button(text="▶️ Возобновить", callback_data="lend:listing:activate")

    builder.button(text="← Назад", callback_data="lend")
    builder.adjust(1)
    return builder.as_markup()
