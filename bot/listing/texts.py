from html import escape

from django.utils import timezone
from rentals import exceptions
from rentals.choices import ListingStatus
from rentals.models import Listing

from .validators import MAX_DESCRIPTION_LENGTH

EMPTY = """
📝 <b>Моё объявление</b>

У тебя пока нет объявления.

Расскажи о велосипеде, укажи цену за день и выбери свободные даты.
""".strip()

ERRORS = {
    exceptions.InvalidBikeModel: "Напиши марку и модель велосипеда текстом до 100 символов.",
    exceptions.InvalidBatteryCount: "Укажи количество целым числом больше нуля. Например, 2.",
    exceptions.InvalidBatteryCapacity: "Укажи ёмкость текстом до 100 символов. Например, 30 + 45 А·ч.",
    exceptions.ListingAlreadyExists: "У тебя уже есть объявление.",
    exceptions.ListingNotFound: "Объявление не найдено.",
    exceptions.ListingAlreadyPaused: "Объявление уже на паузе.",
    exceptions.ListingAlreadyActive: "Объявление уже активно.",
    exceptions.MissingDates: "Сначала укажи новые свободные даты.",
    exceptions.MicrodistrictUnavailable: "Выбери другой микрорайон.",
}


def menu(listing: Listing | None) -> str:
    if listing is None:
        return EMPTY

    status = (
        "🟢 Объявление активно"
        if listing.status == ListingStatus.ACTIVE
        else "⏸ Объявление на паузе"
    )
    area = listing.microdistrict
    today = timezone.localdate()
    dates = [item.date for item in listing.available_dates.all() if item.date >= today]
    days = ", ".join(day.strftime("%d.%m.%Y") for day in dates[:30])
    if len(dates) > 30:
        days += f" и ещё {len(dates) - 30}"

    equipment = [item.name for item in listing.equipment.all()]
    if listing.custom_equipment:
        equipment.append(listing.custom_equipment)
    photos = len(listing.photo_ids) if isinstance(listing.photo_ids, list) else 0

    text = f"""
📝 <b>Моё объявление</b>

{status}

🚲 <b>{escape(listing.bike_model)}</b>
📍 {escape(area.district.name)}, {escape(area.name)}
💰 {listing.price_per_day} ₽ в день

🔋 <b>Аккумуляторы</b>
Количество — {listing.battery_count}
Ёмкость — {escape(listing.battery_capacity)}

📷 Фотографий — {photos}
""".strip()

    if equipment:
        items = ", ".join(equipment)
        text += f"\n\n🧰 <b>Комплектация</b>\n{escape(items[:800])}"
        if len(items) > 800:
            text += "…"

    text += "\n\n📅 <b>Свободные даты</b>\n"
    text += days or "Свободных дат нет. Обнови график."

    if listing.description:
        text += f"\n\n💬 <b>Условия аренды</b>\n{escape(listing.description[:1500])}"
        if len(listing.description) > 1500:
            text += "…"

    return text


NO_DISTRICTS = "В Перми пока нет доступных районов. Попробуй обновить список позже."
DISTRICT_UNAVAILABLE = "Район больше недоступен. Выбери другой."


def heading(mode: str, step: int) -> str:
    title = "🔄 Заполнение заново" if mode == "refill" else "📝 Создание объявления"
    return f"<b>{title}</b>\n\nШаг {step} из 11"


def districts(mode: str) -> str:
    text = (
        f"{heading(mode, 1)}\n\n📍 <b>В каком районе Перми можно забрать велосипед?</b>"
    )
    if mode == "refill":
        text += "\n\nПрежнее объявление сохранится до подтверждения новой анкеты."
    return text


def microdistricts(mode: str, district_name: str) -> str:
    return f"{heading(mode, 2)}\n\nРайон — {escape(district_name)}\n\n📍 <b>Выбери микрорайон</b>"


def bike_model(mode: str, microdistrict_name: str) -> str:
    return f"""
{heading(mode, 3)}

📍 {escape(microdistrict_name)}

🚲 <b>Марка и модель велосипеда</b>

Напиши марку и модель одним сообщением. Например, Minako V8.
""".strip()


def battery_count(mode: str, model: str) -> str:
    return f"""
{heading(mode, 4)}

🚲 {escape(model)}

🔋 <b>Сколько аккумуляторов ты отдаёшь вместе с велосипедом?</b>

Отправь число. Например, 2.
""".strip()


def battery_capacity(mode: str, count: int) -> str:
    return f"""
{heading(mode, 5)}

🔋 Количество аккумуляторов — {count}

<b>Какая у них ёмкость?</b>

Напиши одним сообщением. Например, 60 А·ч, 2 по 30 А·ч или 30 + 45 А·ч.
""".strip()


EQUIPMENT_UNAVAILABLE = "Часть комплектации больше недоступна. Проверь выбор."
INVALID_CUSTOM_EQUIPMENT = "Напиши свой вариант текстом или нажми «Назад»."


def equipment(mode: str, capacity: str, custom: str) -> str:
    text = f"""
{heading(mode, 6)}

🔋 Ёмкость — {escape(capacity)}

🧰 <b>Что отдаёшь вместе с велосипедом?</b>

Можно выбрать несколько предметов. Нажми ещё раз, чтобы снять галочку.
""".strip()
    if custom:
        text += f"\n\n<b>Свой вариант</b>\n{escape(custom[:800])}"
        if len(custom) > 800:
            text += "…"
    return text


def custom_equipment(mode: str, custom: str) -> str:
    text = f"""
{heading(mode, 6)}

🧰 <b>Свой вариант</b>

Перечисли дополнительные предметы одним сообщением. Например, насос и запасная камера.
""".strip()
    if custom:
        text += f"\n\nСейчас указано — {escape(custom[:800])}"
    return text


INVALID_PHOTO = "Отправь фотографию через галерею Telegram."
MISSING_PHOTOS = "Добавь хотя бы одну фотографию."
STALE_PHOTO = "Список фотографий изменился. Выбери фото ещё раз."


def photos(mode: str, count: int, skipped: int = 0) -> str:
    text = f"""
{heading(mode, 7)}

📷 <b>Фотографии велосипеда</b>

Отправь от 1 до 5 фотографий по одной или альбомом. Первое фото станет обложкой.

Добавлено — {count} из 5
""".strip()
    if skipped:
        text += f"\n\nПропущено — {skipped}. Принимаю только фотографии, максимум 5."
    if count == 5:
        text += "\n\nЧтобы добавить другое фото, сначала удали одно из списка."
    return text


INVALID_PRICE = "Введи сумму больше нуля в целых рублях. Например, 650."


def price_per_day(mode: str) -> str:
    return f"""
{heading(mode, 8)}

💰 <b>Сколько стоит день аренды?</b>

Напиши сумму в рублях без копеек. Например, 650.
""".strip()


def dates(mode: str, price: int) -> str:
    return f"""
{heading(mode, 9)}

💰 {price} ₽ в день

📅 <b>Свободные даты</b>

Отметь дни, когда велосипед свободен, и нажми «Готово». Чтобы снять отметку, нажми на дату ещё раз.
""".strip()


INVALID_DESCRIPTION = "Отправь условия текстом или выбери действие под сообщением."


def description_too_long(length: int) -> str:
    return f"Сократи текст до {MAX_DESCRIPTION_LENGTH} символов. Сейчас {length}."


def description(mode: str, saved: str) -> str:
    text = f"""
{heading(mode, 10)}

💬 <b>Условия аренды</b>

Укажи, когда можно забрать и вернуть велосипед, нужен ли залог и сколько он составляет.

Отправь одно сообщение до {MAX_DESCRIPTION_LENGTH} символов без контактных данных.
""".strip()
    if saved:
        return f"{text}\n\n<b>Сейчас указано</b>\n{escape(saved)}"
    return f"{text}\n\nЕсли условий нет, нажми «Пропустить»."


def confirmation(mode: str, description: str) -> str:
    return f"""
{heading(mode, 11)}

💬 <b>Условия аренды</b>
{escape(description) or "Не указаны"}

Предпросмотр и публикация пока в разработке.
""".strip()
