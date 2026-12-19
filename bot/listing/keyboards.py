from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from locations.models import District, Microdistrict
from rentals.choices import ListingStatus
from rentals.models import Equipment

from .callbacks import EquipmentCallback, LocationCallback, RemovePhotoCallback


def menu(
    status: ListingStatus | None, *, truncated: bool = False
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status is None:
        builder.button(
            text="➕ Создать объявление", callback_data="lend:listing:create"
        )
    else:
        if truncated:
            builder.button(
                text="Показать полностью", callback_data="lend:listing:details"
            )
        builder.button(text="✏️ Редактировать", callback_data="lend:listing:edit")
        builder.button(text="📸 Все фотографии", callback_data="lend:listing:album")
        builder.button(text="📅 Изменить график", callback_data="lend:listing:schedule")
        builder.button(text="🔄 Пересоздать", callback_data="lend:listing:warn")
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


def districts(items: list[District], *, back: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not items:
        builder.button(text="Обновить", callback_data="lend:listing:refresh")
    for item in items:
        builder.button(
            text=item.name, callback_data=LocationCallback(kind="district", id=item.pk)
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


def navigation() -> InlineKeyboardMarkup:
    return add_navigation(InlineKeyboardBuilder())


def equipment(
    items: list[Equipment], selected: set[int], has_custom: bool
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.button(
            text=f"✅ {item.name}" if item.pk in selected else item.name,
            callback_data=EquipmentCallback(id=item.pk),
        )
    builder.button(
        text="✏️ Изменить свой вариант" if has_custom else "➕ Свой вариант",
        callback_data="lend:listing:custom",
    )
    builder.button(
        text="Готово" if selected or has_custom else "Пропустить",
        callback_data="lend:listing:equipment_done",
    )
    return add_navigation(builder)


def custom_equipment(has_custom: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if has_custom:
        builder.button(
            text="Удалить свой вариант", callback_data="lend:listing:clear_custom"
        )
    return add_navigation(builder)


def photos(count: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index in range(count):
        builder.button(
            text="🗑 Удалить фото 1 (обложка)"
            if index == 0
            else f"🗑 Удалить фото {index + 1}",
            callback_data=RemovePhotoCallback(index=index, count=count),
        )
    if count:
        builder.button(
            text="📸 Посмотреть", callback_data="lend:listing:preview_photos"
        )
        builder.button(text="🗑 Удалить все", callback_data="lend:listing:clear")
        builder.button(text="Продолжить →", callback_data="lend:listing:photos_done")
    return add_navigation(builder)


def price_per_day(price: int | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if price is not None:
        builder.button(
            text=f"Оставить {price} ₽", callback_data="lend:listing:keep_price"
        )
    return add_navigation(builder)


def description(has_text: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if has_text:
        builder.button(text="Оставить как есть", callback_data="lend:listing:keep")
    builder.button(
        text="Убрать условия" if has_text else "Пропустить",
        callback_data="lend:listing:skip",
    )
    return add_navigation(builder)


def confirmation(mode: str, token: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="📷 Посмотреть фото", callback_data="lend:listing:preview_photos"
    )
    if mode in ("edit", "preview"):
        for field, label in (
            ("location", "📍 Район и микрорайон"),
            ("bike_model", "🚲 Марка и модель"),
            ("battery_count", "🔋 Количество аккумуляторов"),
            ("battery_capacity", "🔋 Ёмкость аккумуляторов"),
            ("equipment", "🧰 Комплектация"),
            ("photos", "📷 Фотографии"),
            ("price_per_day", "💰 Стоимость за день"),
            ("dates", "📅 Свободные даты"),
            ("description", "💬 Условия аренды"),
        ):
            builder.button(text=label, callback_data=f"lend:listing:edit:{field}")
        if mode == "preview":
            builder.button(text="← Назад", callback_data="lend:listing:preview")
            return builder.adjust(1).as_markup()
        builder.button(
            text="✅ Сохранить изменения", callback_data=f"lend:listing:publish:{token}"
        )
        return add_navigation(builder, back=False)

    builder.button(
        text="Заменить объявление" if mode == "refill" else "Опубликовать",
        callback_data=f"lend:listing:publish:{token}",
    )
    builder.button(text="✏️ Редактировать", callback_data="lend:listing:fields")
    return add_navigation(builder)


def battery_count() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for label in ("1", "2", "3", "Другое"):
        builder.button(text=label, callback_data="lend:listing:count:" + label)
    builder.button(text="← Назад", callback_data="lend:listing:back")
    builder.button(text="❌ Отмена", callback_data="lend:listing:cancel")
    return builder.adjust(3, 1).as_markup()
