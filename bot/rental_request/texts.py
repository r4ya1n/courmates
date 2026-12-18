from datetime import date
from html import escape

from rentals import exceptions
from rentals.choices import RentalRequestStatus
from rentals.models import RentalRequest

from .validators import MAX_DESCRIPTION_LENGTH

EMPTY = """
📝 <b>Моя заявка</b>

У тебя пока нет заявки на аренду велосипеда.

Укажи свой микрорайон, бюджет и удобные даты аренды, чтобы собственники могли предложить тебе напарничество.
""".strip()


def format_dates(dates: list[date]) -> str:
    days = ", ".join(day.strftime("%d.%m.%Y") for day in dates[:30])
    if len(dates) > 30:
        days += f" и ещё {len(dates) - 30}"
    return days


def menu(request: RentalRequest | None) -> str:
    if request is None:
        return EMPTY

    if request.status == RentalRequestStatus.ACTIVE:
        status = "🟢 Поиск активен"
    else:
        status = "⏸ Поиск приостановлен"

    microdistrict = escape(request.microdistrict.name)

    dates = format_dates([item.date for item in request.required_dates.all()])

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


def heading(mode: str, step: int) -> str:
    if mode == "edit":
        return "✏️ <b>Редактирование заявки</b>"
    title = (
        "🔄 <b>Заполнение заново</b>"
        if mode == "refill"
        else "📝 <b>Создание заявки</b>"
    )
    return f"{title}\n\nШаг {step} из 7"


def districts(mode: str) -> str:
    note = (
        " До сохранения прежняя заявка останется без изменений."
        if mode == "refill"
        else ""
    )
    return f"""
{heading(mode, 1)}

📍 <b>В каком районе Перми ты ищешь велосипед?</b>

На следующем шаге ты сможешь выбрать микрорайон.{note}
""".strip()


def microdistricts(mode: str, district_name: str) -> str:
    return f"""
{heading(mode, 2)}

Район — {escape(district_name)}

📍 <b>Выбери микрорайон</b>
""".strip()


def preferred_price(mode: str, name: str) -> str:
    return f"""
{heading(mode, 3)}

📍 {escape(name)}

💰 <b>Сколько ты хочешь платить за день аренды?</b>

Отправь сумму в рублях целым числом, например 500.
""".strip()


def max_price(mode: str, preferred_price: int) -> str:
    return f"""
{heading(mode, 4)}

Желаемая стоимость — {preferred_price} ₽/день.

💰 <b>Сколько ты готов заплатить за день максимум?</b>

Введи целое число от {preferred_price} ₽.
""".strip()


def dates(mode: str, preferred_price: int, max_price: int) -> str:
    return f"""
{heading(mode, 5)}

📅 <b>Даты аренды</b>

Желаемая стоимость — {preferred_price} ₽/день.
Максимальная стоимость — {max_price} ₽/день.

Отметь дни аренды и нажми «Готово». Чтобы снять отметку, нажми на дату ещё раз.
""".strip()


def description(mode: str) -> str:
    return f"""
{heading(mode, 6)}

💬 <b>Пожелания</b>

Что важно учесть владельцу велосипеда?

Например, «Нужен второй аккумулятор».

Отправь одно сообщение до {MAX_DESCRIPTION_LENGTH} символов без контактных данных или нажми «Пропустить».
""".strip()


INVALID_DESCRIPTION = "Отправь текст или нажми «Пропустить»."


def description_too_long(length: int) -> str:
    return f"Сократи пожелания до {MAX_DESCRIPTION_LENGTH} символов. Сейчас {length}."


def confirmation(data: dict) -> str:
    mode = data.get("mode", "create")
    prompt = "Выбери, что изменить" if mode == "edit" else "Проверь свою заявку"
    note = "Заявка ещё не опубликована."
    if mode != "create":
        note = "До сохранения прежняя заявка останется без изменений."
    dates = data["dates"]
    days = format_dates([date.fromisoformat(day) for day in dates])
    description = escape(data["description"]) or "Не указаны"

    return f"""
{heading(mode, 7)}

<b>{prompt}</b>

📍 <b>Микрорайон</b>
{escape(data["microdistrict_name"])}

💰 <b>Бюджет на день</b>
Желаемая стоимость — {data["preferred_price"]} ₽
Максимальная стоимость — {data["max_price"]} ₽

📅 <b>Даты аренды ({len(dates)})</b>
{days or "Выбери даты аренды"}

💬 <b>Пожелания</b>
{description}

{note}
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
