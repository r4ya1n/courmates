from collections.abc import Awaitable, Callable

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from locations.services import get_active_microdistricts
from rentals import exceptions
from rentals.services.equipment import get_active_equipment, validate_equipment_ids
from rentals.services.listing import (
    get_listing,
)
from rentals.services.validation import (
    MAX_LISTING_PHOTOS,
    validate_battery_capacity,
    validate_bike_model,
    validate_photo_ids,
)
from users.models import User

from bot.active_message import reset_flow
from bot.calendar_view import handle_calendar
from bot.forms import Answer, restore_draft, save_description
from bot.notifications import notify_matches
from bot.phone import request_phone
from bot.validators import parse_price

from . import keyboards, screens, texts
from .calendar_view import CalendarCallback
from .callbacks import EquipmentCallback, LocationCallback, RemovePhotoCallback
from .draft import edit_draft, save_draft
from .states import CreateListing
from .validators import parse_battery_count

router = Router()


START_MODES = {
    "lend:listing:schedule": "edit",
    "lend:listing:create": "create",
    "lend:listing:refill": "refill",
    "lend:listing:edit": "edit",
}


@router.callback_query(StateFilter(None), F.data.in_(START_MODES))
async def start_creation(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    assert callback.data is not None
    mode = START_MODES[callback.data]
    listing = await sync_to_async(get_listing)(user=user)
    needs_listing = mode != "create"
    if needs_listing != (listing is not None):
        error = (
            exceptions.ListingNotFound
            if listing is None
            else exceptions.ListingAlreadyExists
        )
        await callback.answer(texts.ERRORS[error], show_alert=True)
        await screens.render_menu(message, listing, state)
        return

    await callback.answer()
    await reset_flow(state, message.message_id)
    await state.update_data(mode=mode)
    if listing is not None:
        await state.update_data(
            listing_id=listing.pk, expected_updated_at=listing.updated_at.isoformat()
        )
    if mode != "edit":
        await screens.districts(message, state)
        return

    assert listing is not None
    await state.update_data(**edit_draft(listing))
    if callback.data == "lend:listing:schedule":
        await state.update_data(before_edit=await state.get_data())
        await screens.dates(message, state)
        return
    await screens.confirmation(message, state)


EDIT_SCREENS = {
    "lend:listing:edit:location": screens.districts,
    "lend:listing:edit:bike_model": screens.bike_model,
    "lend:listing:edit:battery_count": screens.battery_count,
    "lend:listing:edit:battery_capacity": screens.battery_capacity,
    "lend:listing:edit:equipment": screens.equipment,
    "lend:listing:edit:photos": screens.photos,
    "lend:listing:edit:price_per_day": screens.price_per_day,
    "lend:listing:edit:dates": screens.dates,
    "lend:listing:edit:description": screens.description,
}


@router.callback_query(CreateListing.confirmation, F.data.in_(EDIT_SCREENS))
async def edit_field(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    data = await state.get_data()
    assert callback.data is not None
    await state.update_data(before_edit=data)
    await EDIT_SCREENS[callback.data](message, state)


async def next_step(
    message: Message,
    state: FSMContext,
    screen: Callable[[Message, FSMContext], Awaitable[None]],
) -> None:
    if await state.get_value("mode") == "edit" or await state.get_value("before_edit"):
        await screens.confirmation(message, state)
    else:
        await screen(message, state)


@router.callback_query(CreateListing.district, F.data == "lend:listing:refresh")
@router.callback_query(CreateListing.microdistrict, F.data == "lend:listing:back")
async def show_districts(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    await screens.districts(message, state)


@router.callback_query(
    CreateListing.district, LocationCallback.filter(F.kind == "district")
)
async def select_district(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: LocationCallback,
) -> None:
    items = await sync_to_async(get_active_microdistricts)(callback_data.id)
    if not items:
        await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
        await screens.districts(message, state)
        return

    await callback.answer()
    await screens.microdistricts(message, state, items)


@router.callback_query(
    CreateListing.microdistrict, LocationCallback.filter(F.kind == "microdistrict")
)
async def select_microdistrict(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: LocationCallback,
) -> None:
    data = await state.get_data()
    items = await sync_to_async(get_active_microdistricts)(data["district_id"])
    item = next((area for area in items if area.pk == callback_data.id), None)
    if item is None:
        await callback.answer(
            texts.ERRORS[exceptions.MicrodistrictUnavailable], show_alert=True
        )
        if items:
            await screens.microdistricts(message, state, items)
        else:
            await screens.districts(message, state)
        return

    await callback.answer()
    await state.update_data(microdistrict_id=item.pk, microdistrict_name=item.name)
    await next_step(message, state, screens.bike_model)


@router.callback_query(CreateListing.bike_model, F.data == "lend:listing:back")
async def back_to_microdistricts(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    data = await state.get_data()
    if data.get("before_edit"):
        await callback.answer()
        await screens.confirmation(message, state)
        return
    items = await sync_to_async(get_active_microdistricts)(data["district_id"])
    if not items:
        await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
        await screens.districts(message, state)
        return

    await callback.answer()
    await screens.microdistricts(message, state, items)


@router.message(CreateListing.bike_model)
async def set_bike_model(message: Message, state: FSMContext) -> None:
    try:
        model = validate_bike_model(message.text)
    except exceptions.InvalidBikeModel:
        await message.answer(texts.ERRORS[exceptions.InvalidBikeModel])
        return

    await state.update_data(bike_model=model)
    await next_step(message, state, screens.battery_count)


@router.message(CreateListing.battery_count)
async def set_battery_count(message: Message, state: FSMContext) -> None:
    try:
        count = parse_battery_count(message.text)
    except exceptions.InvalidBatteryCount:
        await message.answer(texts.ERRORS[exceptions.InvalidBatteryCount])
        return

    await state.update_data(battery_count=count)
    await next_step(message, state, screens.battery_capacity)


@router.message(CreateListing.battery_capacity)
async def set_battery_capacity(message: Message, state: FSMContext) -> None:
    try:
        capacity = validate_battery_capacity(message.text)
    except exceptions.InvalidBatteryCapacity:
        await message.answer(texts.ERRORS[exceptions.InvalidBatteryCapacity])
        return

    await state.update_data(battery_capacity=capacity)
    await next_step(message, state, screens.equipment)


@router.callback_query(CreateListing.equipment, EquipmentCallback.filter())
async def toggle_equipment(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: EquipmentCallback,
) -> None:
    items = await sync_to_async(get_active_equipment)()
    selected = set(await state.get_value("equipment_ids", []))
    if any(item.pk == callback_data.id for item in items):
        selected.symmetric_difference_update({callback_data.id})
        await state.update_data(equipment_ids=sorted(selected))
        await callback.answer()
    else:
        await callback.answer(texts.EQUIPMENT_UNAVAILABLE, show_alert=True)
    await screens.equipment(message, state, items)


@router.callback_query(CreateListing.equipment, F.data == "lend:listing:custom")
async def enter_custom_equipment(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    await screens.custom_equipment(message, state)


@router.message(CreateListing.custom_equipment)
async def set_custom_equipment(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not value:
        await message.answer(texts.INVALID_CUSTOM_EQUIPMENT)
        return
    await state.update_data(custom_equipment=value)
    await screens.equipment(message, state)


@router.callback_query(
    CreateListing.custom_equipment, F.data == "lend:listing:clear_custom"
)
async def clear_custom_equipment(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    await state.update_data(custom_equipment="")
    await screens.equipment(message, state)


@router.callback_query(CreateListing.equipment, F.data == "lend:listing:equipment_done")
async def finish_equipment(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    selected = await state.get_value("equipment_ids", [])
    try:
        equipment = await sync_to_async(validate_equipment_ids)(selected)
    except exceptions.EquipmentUnavailable:
        await callback.answer(texts.EQUIPMENT_UNAVAILABLE, show_alert=True)
        await screens.equipment(message, state)
        return

    await callback.answer()
    await state.update_data(equipment_names=[item.name for item in equipment])
    await next_step(message, state, screens.photos)


@router.message(CreateListing.photos)
async def add_photos(
    message: Message,
    state: FSMContext,
    collect_album: Callable[[], Awaitable[list[Message]]] | None = None,
) -> None:
    items = await collect_album() if collect_album else [message]
    incoming = [item.photo[-1].file_id for item in items if item.photo]
    if not incoming:
        await message.answer(texts.INVALID_PHOTO)
        return

    photos = await state.get_value("photo_ids", [])
    accepted = incoming[: MAX_LISTING_PHOTOS - len(photos)]
    await state.update_data(photo_ids=photos + accepted)
    await screens.photos(message, state, skipped=len(items) - len(accepted))


@router.callback_query(CreateListing.photos, RemovePhotoCallback.filter())
async def remove_photo(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: RemovePhotoCallback,
) -> None:
    photos = await state.get_value("photo_ids", [])
    index = callback_data.index
    if callback_data.count != len(photos) or index >= len(photos):
        await callback.answer(texts.STALE_PHOTO, show_alert=True)
        return

    await callback.answer()
    await state.update_data(photo_ids=photos[:index] + photos[index + 1 :])
    await screens.photos(message, state)


@router.callback_query(CreateListing.photos, F.data == "lend:listing:photos_done")
async def finish_photos(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    try:
        validate_photo_ids(await state.get_value("photo_ids", []))
    except exceptions.InvalidPhotoIds:
        await callback.answer(texts.MISSING_PHOTOS, show_alert=True)
        return

    await callback.answer()
    await next_step(message, state, screens.price_per_day)


@router.message(CreateListing.price_per_day)
async def set_price_per_day(message: Message, state: FSMContext) -> None:
    price = parse_price(message.text)
    if price is None:
        await message.answer(texts.INVALID_PRICE)
        return

    await state.update_data(price_per_day=price)
    await next_step(message, state, screens.dates)


@router.callback_query(CreateListing.price_per_day, F.data == "lend:listing:keep_price")
async def keep_price(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    if not await state.get_value("price_per_day"):
        await callback.answer(texts.INVALID_PRICE, show_alert=True)
        return

    await callback.answer()
    await next_step(message, state, screens.dates)


@router.callback_query(CreateListing.dates, CalendarCallback.filter())
async def select_dates(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: CalendarCallback,
) -> None:
    if await handle_calendar(callback, message, state, callback_data):
        await next_step(message, state, screens.description)


@router.message(CreateListing.description)
async def set_description(message: Message, state: FSMContext) -> None:
    if await save_description(
        message, state, texts.INVALID_DESCRIPTION, texts.description_too_long
    ):
        await screens.confirmation(message, state)


@router.callback_query(
    CreateListing.description,
    F.data.in_({"lend:listing:skip", "lend:listing:keep"}),
)
async def description_choice(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    if callback.data == "lend:listing:skip":
        await state.update_data(description="")
    await screens.confirmation(message, state)


@router.callback_query(
    StateFilter(CreateListing.confirmation, CreateListing.photos),
    F.data == "lend:listing:preview_photos",
)
async def preview_photos(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    data = await state.get_data()
    try:
        await screens.preview_photos(message, data["photo_ids"])
    except TelegramBadRequest:
        await message.answer(
            "Не удалось показать фотографии. Проверь их в разделе «Фотографии»."
        )


SAVE_ERROR_SCREENS = {
    exceptions.MicrodistrictUnavailable: screens.districts,
    exceptions.InvalidBikeModel: screens.bike_model,
    exceptions.InvalidBatteryCount: screens.battery_count,
    exceptions.InvalidBatteryCapacity: screens.battery_capacity,
    exceptions.EquipmentUnavailable: screens.equipment,
    exceptions.InvalidPhotoIds: screens.photos,
    exceptions.NonPositivePrice: screens.price_per_day,
    exceptions.MissingDates: screens.dates,
    exceptions.PastDates: screens.dates,
}


@router.callback_query(F.data.startswith("lend:listing:publish:"))
async def publish(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    data = await state.get_data()
    token = data.get("confirmation_token")
    if (
        await state.get_state() != CreateListing.confirmation.state
        or not token
        or callback.data != f"lend:listing:publish:{token}"
        or data.get("mode") not in START_MODES.values()
    ):
        await callback.answer("Эта кнопка устарела.")
        return

    if not user.phone:
        await request_phone(callback, message, state, "owner")
        return
    await finish(message, user, state, callback.answer)


async def finish(
    message: Message, user: User, state: FSMContext, answer: Answer
) -> None:
    data = await state.get_data()
    try:
        listing = await sync_to_async(save_draft)(user, data)
    except exceptions.ListingError as error:
        text = texts.ERRORS.get(type(error), "Не удалось сохранить объявление.")
        await answer(text)
        retry = SAVE_ERROR_SCREENS.get(type(error))
        if retry:
            if data["mode"] == "edit":
                await state.update_data(before_edit=data)
            await retry(message, state)
            return
        await reset_flow(state, message.message_id)
        await screens.menu(message, user, state)
        return

    if listing is None:
        await answer("Изменений нет.")
        return

    await reset_flow(state, message.message_id)
    await answer(
        "✅ Изменения сохранены!"
        if data["mode"] == "edit"
        else "✅ Объявление опубликовано!"
    )
    await screens.render_menu(message, listing, state)
    if data["mode"] != "edit":
        await notify_matches(message.bot, listing)


PREVIOUS_STEPS = {
    CreateListing.battery_count.state: screens.bike_model,
    CreateListing.battery_capacity.state: screens.battery_count,
    CreateListing.equipment.state: screens.battery_capacity,
    CreateListing.custom_equipment.state: screens.equipment,
    CreateListing.photos.state: screens.equipment,
    CreateListing.price_per_day.state: screens.photos,
    CreateListing.dates.state: screens.price_per_day,
    CreateListing.description.state: screens.dates,
    CreateListing.confirmation.state: screens.description,
}


@router.callback_query(
    StateFilter(CreateListing.district, *PREVIOUS_STEPS), F.data == "lend:listing:back"
)
async def go_back(callback: CallbackQuery, message: Message, state: FSMContext) -> None:
    await callback.answer()
    current = await state.get_state()
    if current != CreateListing.custom_equipment.state and await restore_draft(
        message, state
    ):
        await screens.confirmation(message, state)
        return
    if current in PREVIOUS_STEPS:
        await PREVIOUS_STEPS[current](message, state)


@router.callback_query(CreateListing.photos, F.data == "lend:listing:clear")
async def clear_photos(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    await state.update_data(photo_ids=[])
    await screens.photos(message, state)


@router.callback_query(CreateListing.confirmation, F.data == "lend:listing:fields")
async def fields(callback: CallbackQuery, message: Message) -> None:
    await callback.answer()
    await message.edit_reply_markup(reply_markup=keyboards.confirmation("preview", ""))


@router.callback_query(CreateListing.confirmation, F.data == "lend:listing:preview")
async def preview(callback: CallbackQuery, message: Message, state: FSMContext) -> None:
    await callback.answer()
    await screens.confirmation(message, state)


@router.callback_query(
    CreateListing.battery_count, F.data.regexp("^lend:listing:count:([123]|Другое)$")
)
async def choose_count(
    callback: CallbackQuery, message: Message, state: FSMContext
) -> None:
    await callback.answer()
    value = callback.data.split(":")[-1]
    if value == "Другое":
        await message.edit_text(
            "Введите количество аккумуляторов числом.",
            reply_markup=keyboards.navigation(),
        )
        return
    await state.update_data(battery_count=int(value))
    await next_step(message, state, screens.battery_capacity)
