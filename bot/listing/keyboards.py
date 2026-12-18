from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from locations.models import District, Microdistrict
from rentals.choices import ListingStatus

from .callbacks import LocationCallback


def menu(status: ListingStatus | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status is None:
        builder.button(
            text="➕ Создать объявление", callback_data="lend:listing:create"
        )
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


def add_navigation(
    builder: InlineKeyboardBuilder, *, back: bool = True
) -> InlineKeyboardMarkup:
    if back:
        builder.button(text="← Назад", callback_data="lend:listing:back")
    builder.button(text="❌ Отмена", callback_data="lend:listing:cancel")
    builder.adjust(1)
    return builder.as_markup()


def districts(items: list[District]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not items:
        builder.button(text="Обновить", callback_data="lend:listing:refresh")
    for item in items:
        builder.button(
            text=item.name, callback_data=LocationCallback(kind="district", id=item.pk)
        )
    return add_navigation(builder, back=False)


def microdistricts(items: list[Microdistrict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.button(
            text=item.name,
            callback_data=LocationCallback(kind="microdistrict", id=item.pk),
        )
    return add_navigation(builder)


def navigation() -> InlineKeyboardMarkup:
    return add_navigation(InlineKeyboardBuilder())
