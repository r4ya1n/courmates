from html import escape

from rentals.choices import RentalRequestStatus
from rentals.models import RentalRequest

EMPTY_RENTAL_REQUEST_TEXT = """
📝 <b>Моя заявка</b>

У тебя пока нет заявки на аренду велосипеда.

Укажи свой микрорайон, бюджет и удобные даты аренды, чтобы собственники могли предложить тебе напарничество.
""".strip()


def rental_request_text(
    rental_request: RentalRequest | None,
) -> str:

    if rental_request is None:
        return EMPTY_RENTAL_REQUEST_TEXT

    if rental_request.status == RentalRequestStatus.ACTIVE:
        status = "🟢 Поиск активен"
    else:
        status = "⏸ Поиск приостановлен"

    microdistrict = escape(rental_request.microdistrict.name)

    dates = ", ".join(
        item.date.strftime("%d.%m.%Y") for item in rental_request.required_dates.all()
    )

    text = f"""
📝 <b>Моя заявка</b>

{status}

📍 <b>Микрорайон</b>
{microdistrict}

💰 <b>Бюджет на день</b>
Желаемая стоимость — {rental_request.preferred_price} ₽
Максимальная стоимость — {rental_request.max_price} ₽

📅 <b>Даты аренды</b>
{dates or "Не указаны"}
""".strip()

    if rental_request.description:
        description = escape(rental_request.description)

        text += f"\n\n💬 <b>Пожелания</b>\n{description}"

    return text


RENTAL_REQUEST_DISTRICT_TEXT = """
📝 <b>Создание заявки</b>

Шаг 1 из 7

📍 <b>В каком районе Перми ты ищешь велосипед?</b>

На следующем шаге ты сможешь выбрать микрорайон.
""".strip()

def rental_request_microdistrict_text(
    district_name: str,
) -> str:

    return f"""
📝 <b>Создание заявки</b>

Шаг 2 из 7

Район — {escape(district_name)}

📍 <b>Выбери микрорайон</b>
""".strip()