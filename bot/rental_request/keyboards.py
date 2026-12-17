from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from locations.models import District, Microdistrict
from rentals.choices import RentalRequestStatus

from .callbacks import LocationCallback


def menu(status: RentalRequestStatus | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if status is None:
        builder.button(
            text="➕ Создать заявку",
            callback_data="rent:rental_request:create",
        )
    else:
        builder.button(
            text="✏️ Редактировать",
            callback_data="rent:rental_request:edit",
        )

        builder.button(
            text="🔄 Заполнить заново",
            callback_data="rent:rental_request:refill",
        )

        if status == RentalRequestStatus.ACTIVE:
            builder.button(
                text="⏸ Приостановить поиск",
                callback_data="rent:rental_request:pause",
            )
        elif status == RentalRequestStatus.PAUSED:
            builder.button(
                text="▶️ Возобновить поиск",
                callback_data="rent:rental_request:activate",
            )

    builder.button(
        text="← Назад",
        callback_data="rent",
    )

    builder.adjust(1)

    return builder.as_markup()


def add_navigation(
    builder: InlineKeyboardBuilder, back: str | None = None
) -> InlineKeyboardMarkup:
    if back:
        builder.button(text="← Назад", callback_data=f"rent:rental_request:back:{back}")
    builder.button(text="❌ Отмена", callback_data="rent:rental_request:cancel")
    builder.adjust(1)
    return builder.as_markup()


def districts(items: list[District]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not items:
        builder.button(text="Обновить", callback_data="rent:rental_request:refresh")
    for item in items:
        builder.button(
            text=item.name,
            callback_data=LocationCallback(kind="district", id=item.pk),
        )
    return add_navigation(builder)


def microdistricts(items: list[Microdistrict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.button(
            text=item.name,
            callback_data=LocationCallback(kind="microdistrict", id=item.pk),
        )
    return add_navigation(builder, back="district")


def navigation(back: str) -> InlineKeyboardMarkup:
    return add_navigation(InlineKeyboardBuilder(), back)
