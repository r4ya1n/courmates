from secrets import token_hex

from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InputMediaPhoto, Message
from asgiref.sync import sync_to_async
from locations.models import Microdistrict
from locations.services import get_active_districts
from rentals.choices import ListingStatus
from rentals.models import Equipment, Listing
from rentals.services.equipment import get_active_equipment
from rentals.services.listing import get_listing
from users.models import User

from bot.active_message import send_screen, show_prompt
from bot.calendar_view import show_calendar

from . import keyboards, texts
from .calendar_view import CalendarCallback
from .states import CreateListing


async def menu(message: Message, user: User, state: FSMContext) -> None:
    listing = await sync_to_async(get_listing)(user=user)
    await render_menu(message, listing, state)


async def render_menu(
    message: Message,
    listing: Listing | None,
    state: FSMContext,
    *,
    show_photo: bool = True,
) -> None:
    status = ListingStatus(listing.status) if listing else None
    text = texts.menu(listing)
    photos = listing.photo_ids if listing else []
    cover = photos[0] if isinstance(photos, list) and photos else None

    if show_photo and isinstance(cover, str) and cover.strip():
        caption = texts.photo_caption(text)
        keyboard = keyboards.menu(status, truncated=caption != text)
        try:
            if message.photo and message.photo[-1].file_id == cover:
                await message.edit_caption(caption=caption, reply_markup=keyboard)
            else:
                await message.edit_media(
                    media=InputMediaPhoto(media=cover, caption=caption),
                    reply_markup=keyboard,
                )
            return
        except TelegramBadRequest as error:
            if "message is not modified" in error.message:
                return
            # A saved Telegram file_id may no longer be valid for this bot.

    if message.photo:
        await send_screen(message, state, text, keyboards.menu(status), step=None)
    else:
        await _edit(message, text, keyboards.menu(status))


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
    keyboard = keyboards.districts(items, back=mode == "edit")
    if message.photo:
        await send_screen(message, state, text, keyboard, CreateListing.district)
    else:
        await _edit(message, text, keyboard)
        await state.set_state(CreateListing.district)
    await state.update_data(
        district_id=None, microdistrict_id=None, microdistrict_name=None
    )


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
        district_id=district.pk,
        district_name=district.name,
        microdistrict_id=None,
        microdistrict_name=None,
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
        message, state, text, CreateListing.battery_count, keyboards.battery_count()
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
    if data["mode"] != "edit" and data.get("photo_ids"):
        try:
            await message.answer_photo(data["photo_ids"][0], caption="Обложка")
        except TelegramBadRequest:
            await message.answer("Обложка недоступна. Проверьте фотографии.")
    token = token_hex(8)
    show = send_screen if message.photo or data["mode"] != "edit" else show_prompt
    await show(
        message,
        state,
        texts.confirmation(data)
        + "\n\n🔒 Не указывайте контакты в анкете. Обмен ими доступен после принятия отклика.",
        step=CreateListing.confirmation,
        keyboard=keyboards.confirmation(data["mode"], token),
    )
    await state.update_data(confirmation_token=token, before_edit=None)


async def preview_photos(message: Message, photo_ids: list[str]) -> None:
    if len(photo_ids) == 1:
        await message.answer_photo(photo_ids[0], caption="Обложка")
        return
    await message.answer_media_group(
        media=[
            InputMediaPhoto(media=file_id, caption="Обложка" if index == 0 else None)
            for index, file_id in enumerate(photo_ids)
        ]
    )
