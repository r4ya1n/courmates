from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, Message
from asgiref.sync import sync_to_async
from locations.models import Microdistrict
from locations.services import get_active_districts
from rentals.choices import ListingStatus
from rentals.models import Equipment, Listing
from rentals.services.equipment import get_active_equipment
from rentals.services.listing import get_listing
from users.models import User

from bot.active_message import show_prompt
from bot.calendar_view import show_calendar

from . import keyboards, texts
from .calendar_view import CalendarCallback
from .states import CreateListing


async def menu(message: Message, user: User) -> None:
    listing = await sync_to_async(get_listing)(user=user)
    await render_menu(message, listing)


async def render_menu(message: Message, listing: Listing | None) -> None:
    status = ListingStatus(listing.status) if listing else None
    await _edit(message, texts.menu(listing), keyboards.menu(status))


async def _edit(message: Message, text: str, keyboard: InlineKeyboardMarkup) -> None:
    try:
        await message.edit_text(text, reply_markup=keyboard)
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


async def districts(message: Message, state: FSMContext) -> None:
    items = await sync_to_async(get_active_districts)()
    mode = await state.get_value("mode", "create")
    text = texts.districts(mode) if items else texts.NO_DISTRICTS
    await _edit(message, text, keyboards.districts(items))
    await state.update_data(
        district_id=None, microdistrict_id=None, microdistrict_name=None
    )
    await state.set_state(CreateListing.district)


async def microdistricts(
    message: Message, state: FSMContext, items: list[Microdistrict]
) -> None:
    district = items[0].district
    mode = await state.get_value("mode", "create")
    await _edit(
        message,
        texts.microdistricts(mode, district.name),
        keyboards.microdistricts(items),
    )
    await state.update_data(
        district_id=district.pk, microdistrict_id=None, microdistrict_name=None
    )
    await state.set_state(CreateListing.microdistrict)


async def bike_model(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = texts.bike_model(data["mode"], data["microdistrict_name"])
    await _edit(message, text, keyboards.navigation())
    await state.set_state(CreateListing.bike_model)


async def battery_count(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = texts.battery_count(data["mode"], data["bike_model"])
    await show_prompt(
        message, state, text, CreateListing.battery_count, keyboards.navigation()
    )


async def battery_capacity(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = texts.battery_capacity(data["mode"], data["battery_count"])
    await show_prompt(
        message, state, text, CreateListing.battery_capacity, keyboards.navigation()
    )


async def equipment(
    message: Message, state: FSMContext, items: list[Equipment] | None = None
) -> None:
    if items is None:
        items = await sync_to_async(get_active_equipment)()
    data = await state.get_data()
    selected = set(data.get("equipment_ids", []))
    selected.intersection_update(item.pk for item in items)
    custom = data.get("custom_equipment", "")
    text = texts.equipment(data["mode"], data["battery_capacity"], custom)
    keyboard = keyboards.equipment(items, selected, bool(custom))
    if await state.get_state() == CreateListing.equipment.state:
        await _edit(message, text, keyboard)
    else:
        await show_prompt(message, state, text, CreateListing.equipment, keyboard)
    await state.update_data(equipment_ids=sorted(selected))


async def custom_equipment(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    custom = data.get("custom_equipment", "")
    await _edit(
        message,
        texts.custom_equipment(data["mode"], custom),
        keyboards.custom_equipment(bool(custom)),
    )
    await state.set_state(CreateListing.custom_equipment)


async def photos(message: Message, state: FSMContext, *, skipped: int = 0) -> None:
    data = await state.get_data()
    count = len(data.get("photo_ids", []))
    await show_prompt(
        message,
        state,
        texts.photos(data["mode"], count, skipped),
        CreateListing.photos,
        keyboards.photos(count),
    )


async def price_per_day(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await _edit(
        message,
        texts.price_per_day(data["mode"]),
        keyboards.price_per_day(data.get("price_per_day")),
    )
    await state.set_state(CreateListing.price_per_day)


async def dates(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = texts.dates(data["mode"], data["price_per_day"])
    await show_calendar(message, state, text, CreateListing.dates, CalendarCallback)


async def description(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    saved = data.get("description", "")
    await _edit(
        message,
        texts.description(data["mode"], saved),
        keyboards.description(bool(saved)),
    )
    await state.set_state(CreateListing.description)


async def confirmation(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = texts.confirmation(data["mode"], data.get("description", ""))
    await show_prompt(
        message, state, text, CreateListing.confirmation, keyboards.navigation()
    )
