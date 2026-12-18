from datetime import date
from html import escape

from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import InlineKeyboardMarkup, Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from locations.models import District, Microdistrict
from locations.services import get_active_districts, get_active_microdistricts
from rentals.choices import RentalRequestStatus
from rentals.services.rental_request import get_rental_request
from users.models import User

from bot.active_message import send_screen

from . import keyboards, texts
from .calendar_view import calendar_keyboard, week_start
from .states import CreateRequest


async def menu(message: Message, user: User):
    request = await sync_to_async(get_rental_request)(user=user)
    status = RentalRequestStatus(request.status) if request else None
    try:
        await message.edit_text(
            texts.menu(request), reply_markup=keyboards.menu(status)
        )
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


async def districts(
    message: Message, state: FSMContext, items: list[District] | None = None
):
    if items is None:
        items = await sync_to_async(get_active_districts)()
    mode = await state.get_value("mode", "create")
    text = texts.districts(mode) if items else texts.NO_DISTRICTS
    await message.edit_text(
        text, reply_markup=keyboards.districts(items, back=mode == "edit")
    )
    await state.set_state(CreateRequest.district)


async def unavailable_district(message: Message, state: FSMContext):
    await districts(message, state)
    await state.update_data(
        district_id=None, microdistrict_id=None, microdistrict_name=None
    )


async def microdistricts(
    message: Message, state: FSMContext, items: list[Microdistrict] | None = None
) -> str | None:
    if items is None:
        data = await state.get_data()
        items = await sync_to_async(get_active_microdistricts)(data["district_id"])
        if not items:
            await unavailable_district(message, state)
            return texts.DISTRICT_UNAVAILABLE

        if not any(item.pk == data.get("microdistrict_id") for item in items):
            await state.update_data(microdistrict_id=None, microdistrict_name=None)

    mode = await state.get_value("mode", "create")
    district = items[0].district
    await message.edit_text(
        texts.microdistricts(mode, district.name),
        reply_markup=keyboards.microdistricts(items),
    )
    await state.set_state(CreateRequest.microdistrict)


async def preferred_price(message: Message, state: FSMContext):
    data = await state.get_data()
    await message.edit_text(
        texts.preferred_price(data.get("mode", "create"), data["microdistrict_name"]),
        reply_markup=keyboards.navigation(),
    )
    await state.set_state(CreateRequest.preferred_price)


async def max_price(message: Message, state: FSMContext):
    data = await state.get_data()
    text = texts.max_price(data.get("mode", "create"), data["preferred_price"])
    await show_prompt(
        message, state, text, CreateRequest.max_price, keyboards.navigation()
    )


async def dates(
    message: Message,
    state: FSMContext,
    *,
    week: date | None = None,
    selected: set[str] | None = None,
):
    data = await state.get_data()
    today = timezone.localdate()
    if week is None:
        week = date.fromisoformat(data.get("calendar_week", today.isoformat()))
    week = max(week_start(week), week_start(today))
    if selected is None:
        selected = set(data.get("dates", []))
    selected = {day for day in selected if day >= today.isoformat()}
    text = texts.dates(
        data.get("mode", "create"), data["preferred_price"], data["max_price"]
    )
    keyboard = calendar_keyboard(week, today, selected)
    await show_prompt(message, state, text, CreateRequest.dates, keyboard)
    await state.update_data(calendar_week=week.isoformat(), dates=sorted(selected))


async def description(message: Message, state: FSMContext):
    saved = await state.get_value("description") or ""
    text = texts.description(await state.get_value("mode", "create"))
    if saved:
        text += (
            f"\n\n<b>Сейчас указано:</b>\n{escape(saved)}\n\n"
            "«Пропустить» уберёт этот текст."
        )

    await message.edit_text(
        text, reply_markup=keyboards.description(has_text=bool(saved))
    )
    await state.set_state(CreateRequest.description)


async def confirmation(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.pop("before_edit", None):
        await state.set_data(data)
    await show_prompt(
        message,
        state,
        texts.confirmation(data),
        CreateRequest.confirmation,
        keyboards.confirmation(data.get("mode", "create")),
    )


async def show_prompt(
    message: Message,
    state: FSMContext,
    text: str,
    step: State,
    keyboard: InlineKeyboardMarkup,
):
    previous_id = await state.get_value("active_message_id")

    if message.message_id == previous_id:
        await message.edit_text(text, reply_markup=keyboard)
        await state.set_state(step)
        return

    await send_screen(message, state, text, keyboard, step)
