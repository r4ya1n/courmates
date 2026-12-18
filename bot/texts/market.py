from html import escape

from bot.rental_request.texts import format_dates


def bike(card):
    item = card.listing
    area = item.microdistrict
    lines = ["🆕 Новое объявление"] if card.new else []
    lines += [
        f"🚲 <b>{escape(item.bike_model)}</b>",
        f"📍 {escape(area.district.name)}, {escape(area.name)}",
        f"💰 {item.price_per_day} ₽/день",
    ]
    if card.required:
        overlap = len(card.common)
        total = len(card.required)
        lines += [
            "В вашем микрорайоне" if card.same else f"📏 ~{card.km:.1f} км от вас".replace(".", ","),
            f"📅 Совпадение графика — {overlap / total:.0%}",
            f"Подходит {overlap} из {total} дней",
        ]
    lines.append(f"\n🔋 Аккумуляторы — {item.battery_count} шт.\nЁмкость — {escape(item.battery_capacity)}")
    equipment = [e.name for e in item.equipment.all()]
    if item.custom_equipment:
        equipment.append(item.custom_equipment)
    if equipment:
        lines.append("🎒 " + escape(", ".join(equipment)[:700]))
    if card.required:
        for title, days in [("✅ Подходят вам", card.common),
                            ("➕ Другие даты", card.available - card.common)]:
            lines.append(f"\n{title} ({len(days)})\n{format_dates(sorted(days)) or '—'}")
    else:
        lines.append("\n📅 Свободные даты\n" + format_dates(sorted(card.available)))
    if item.description:
        lines.append("\n💬 " + escape(item.description[:1400]))
    return "\n".join(lines)
