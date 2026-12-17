from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from locations.models import District, Microdistrict
from rentals.choices import RentalRequestStatus


def rental_request_keyboard(
    status: RentalRequestStatus | None,
) -> InlineKeyboardMarkup:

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


def rental_request_district_keyboard(
    districts: list[District],
) -> InlineKeyboardMarkup:

    builder = InlineKeyboardBuilder()

    for district in districts:
        builder.button(
            text=district.name,
            callback_data=f"rent:rental_request:district:{district.pk}",
        )

    builder.button(
        text="❌ Отмена",
        callback_data="rent:rental_request:cancel",
    )

    builder.adjust(1)

    return builder.as_markup()


def rental_request_microdistrict_keyboard(
    microdistricts: list[Microdistrict],
) -> InlineKeyboardMarkup:

    builder = InlineKeyboardBuilder()

    for microdistrict in microdistricts:
        builder.button(
            text=microdistrict.name,
            callback_data=(f"rent:rental_request:microdistrict:{microdistrict.pk}"),
        )

    builder.button(
        text="← Назад",
        callback_data="rent:rental_request:back:district",
    )

    builder.button(
        text="❌ Отмена",
        callback_data="rent:rental_request:cancel",
    )

    builder.adjust(1)

    return builder.as_markup()
