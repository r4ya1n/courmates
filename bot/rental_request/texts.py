from html import escape

from rentals import exceptions
from rentals.choices import RentalRequestStatus
from rentals.models import RentalRequest

EMPTY = """
📝 <b>Моя заявка</b>

У тебя пока нет заявки на аренду велосипеда.

Укажи свой микрорайон, бюджет и удобные даты аренды, чтобы собственники могли предложить тебе напарничество.
""".strip()


def menu(request: RentalRequest | None) -> str:
    if request is None:
        return EMPTY

    if request.status == RentalRequestStatus.ACTIVE:
        status = "🟢 Поиск активен"
    else:
        status = "⏸ Поиск приостановлен"

    microdistrict = escape(request.microdistrict.name)

    dates = ", ".join(
        item.date.strftime("%d.%m.%Y") for item in request.required_dates.all()
    )

    text = f"""
📝 <b>Моя заявка</b>

{status}

📍 <b>Микрорайон</b>
{microdistrict}

💰 <b>Бюджет на день</b>
Желаемая стоимость — {request.preferred_price} ₽
Максимальная стоимость — {request.max_price} ₽

📅 <b>Даты аренды</b>
{dates or "Не указаны"}
""".strip()

    if request.description:
        description = escape(request.description)

        text += f"\n\n💬 <b>Пожелания</b>\n{description}"

    return text


DISTRICTS = """
📝 <b>Создание заявки</b>

Шаг 1 из 7

📍 <b>В каком районе Перми ты ищешь велосипед?</b>

На следующем шаге ты сможешь выбрать микрорайон.
""".strip()


def microdistricts(district_name: str) -> str:
    return f"""
📝 <b>Создание заявки</b>

Шаг 2 из 7

Район — {escape(district_name)}

📍 <b>Выбери микрорайон</b>
""".strip()


def preferred_price(name: str) -> str:
    return f"""
📝 <b>Создание заявки</b>

Шаг 3 из 7

📍 {escape(name)}

💰 <b>Сколько ты хочешь платить за день аренды?</b>

Отправь сумму в рублях целым числом, например 500.
""".strip()


def max_price(preferred_price: int) -> str:
    return f"""
📝 <b>Создание заявки</b>

Шаг 4 из 7

Желаемая стоимость — {preferred_price} ₽/день.

💰 <b>Сколько ты готов заплатить за день максимум?</b>

Введи целое число от {preferred_price} ₽.
""".strip()


def dates(preferred_price: int, max_price: int) -> str:
    return f"""
📝 <b>Создание заявки</b>

Шаг 5 из 7

📅 <b>Даты аренды</b>

Желаемая стоимость — {preferred_price} ₽/день.
Максимальная стоимость — {max_price} ₽/день.

Отметь дни аренды и нажми «Готово». Чтобы снять отметку, нажми на дату ещё раз.
""".strip()


DESCRIPTION = """
📝 <b>Создание заявки</b>

Шаг 6 из 7

💬 <b>Пожелания</b>

Добавить пожелания пока нельзя. Можно вернуться и изменить даты.
""".strip()


INVALID_MAX_PRICE = (
    "Максимальная стоимость не может быть ниже желаемой. Введи сумму ещё раз."
)
NO_DISTRICTS = "Пока нет доступных районов."
DISTRICT_UNAVAILABLE = "В этом районе нет доступных микрорайонов. Выбери другой район."
INVALID_PRICE = "Введи положительную сумму в целых рублях. Например, 500."

ERRORS = {
    exceptions.RentalRequestAlreadyExists: "У тебя уже есть заявка.",
    exceptions.RentalRequestNotFound: "Заявка не найдена.",
    exceptions.RentalRequestAlreadyPaused: "Поиск уже приостановлен.",
    exceptions.RentalRequestAlreadyActive: "Поиск уже активен.",
    exceptions.PastDates: "Обнови график. В нём есть прошедшие даты.",
    exceptions.MissingDates: "Выбери хотя бы одну дату аренды.",
    exceptions.MicrodistrictUnavailable: "Выбери другой микрорайон.",
    exceptions.NonPositivePrice: "Укажи цены больше нуля.",
    exceptions.InvalidPriceRange: "Проверь максимальную цену.",
}
