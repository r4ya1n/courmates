from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from rentals.services.search import Card


def buttons(*rows: tuple[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for label, action in rows:
        if action.startswith("https://"):
            builder.button(text=label, url=action)
        else:
            builder.button(text=label, callback_data=action)
    return builder.adjust(1).as_markup()


def card_buttons(
    card: Card, *, next_page: bool = False, active: bool = True
) -> InlineKeyboardMarkup:
    rows = [
        (f"📸 Все фотографии ({len(card.listing.photo_ids)})", "photos:" + card.key),
        (
            "✅ Отклик отправлен" if card.pending else "💬 Откликнуться",
            "apply:" + card.key,
        ),
    ]
    if next_page:
        rows.append(("🚲 Следующий байк", "browse:next"))
    if active:
        rows.append(("← Назад", "rent:search"))
    return buttons(*rows)
