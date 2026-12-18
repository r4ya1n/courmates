from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from locations.models import District, Microdistrict
from rentals.choices import RentalRequestStatus

from .callbacks import LocationCallback


def menu(status: RentalRequestStatus | None, notify: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if status is None:
        builder.button(
            text="➕ Создать заявку",
            callback_data="rent:rental_request:create",
        )
    else:
        builder.button(
            text="📅 Изменить график",
            callback_data="rent:rental_request:schedule",
        )
        builder.button(
            text="✏️ Редактировать",
            callback_data="rent:rental_request:edit",
        )

        builder.button(
            text="🔔 Уведомления включены" if notify else "🔕 Уведомления выключены",
            callback_data="rent:rental_request:notify",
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
    builder: InlineKeyboardBuilder, *, back: bool = True
) -> InlineKeyboardMarkup:
    if back:
        builder.button(text="← Назад", callback_data="rent:rental_request:back")
    builder.button(text="❌ Отмена", callback_data="rent:rental_request:cancel")
    builder.adjust(1)
    return builder.as_markup()


def districts(items: list[District], *, back: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not items:
        builder.button(text="Обновить", callback_data="rent:rental_request:refresh")
    for item in items:
        builder.button(
            text=item.name,
            callback_data=LocationCallback(kind="district", id=item.pk),
        )
    return add_navigation(builder, back=back)


def microdistricts(items: list[Microdistrict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.button(
            text=item.name,
            callback_data=LocationCallback(kind="microdistrict", id=item.pk),
        )
    return add_navigation(builder)


def description(has_text: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if has_text:
        builder.button(
            text="Оставить как есть", callback_data="rent:rental_request:keep"
        )
    builder.button(text="Пропустить", callback_data="rent:rental_request:skip")
    return add_navigation(builder)


def confirmation(mode: str = "create") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if mode == "edit":
        for field, label in (
            ("location", "📍 Микрорайон"),
            ("preferred_price", "Желаемая стоимость"),
            ("max_price", "Максимальная стоимость"),
            ("dates", "📅 Даты аренды"),
            ("description", "💬 Пожелания"),
        ):
            builder.button(
                text=label, callback_data=f"rent:rental_request:edit:{field}"
            )

    if mode == "create":
        builder.button(
            text="✅ Опубликовать заявку", callback_data="rent:rental_request:publish"
        )
    else:
        builder.button(
            text="✅ Сохранить изменения", callback_data="rent:rental_request:save"
        )
    return add_navigation(builder, back=mode != "edit")


def navigation() -> InlineKeyboardMarkup:
    return add_navigation(InlineKeyboardBuilder())
