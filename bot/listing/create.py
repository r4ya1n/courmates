from collections.abc import Awaitable, Callable
from datetime import date, datetime

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from locations.models import Microdistrict
from locations.services import get_active_microdistricts
from rentals import exceptions
from rentals.models import Listing
from rentals.services.equipment import get_active_equipment, validate_equipment_ids
from rentals.services.listing import (
    ListingForm,
    create_listing,
    get_listing,
    recreate_listing,
    update_listing,
)
from rentals.services.validation import (
    validate_battery_capacity,
    validate_bike_model,
    validate_photo_ids,
)
from users.models import User

from bot.notifications import notify_matches
from bot.phone import request_phone
from bot.active_message import reset_flow
from bot.calendar_view import handle_calendar
from bot.validators import parse_price

from . import keyboards, screens, texts
from .calendar_view import CalendarCallback
from .callbacks import EquipmentCallback, LocationCallback, RemovePhotoCallback
from .states import CreateListing
from .validators import MAX_DESCRIPTION_LENGTH, parse_battery_count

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
):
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
    area = listing.microdistrict
    equipment = list(listing.equipment.all())
    today = timezone.localdate()
    original = {
        "microdistrict_id": area.pk,
        "bike_model": listing.bike_model,
        "battery_count": listing.battery_count,
        "battery_capacity": listing.battery_capacity,
        "equipment_ids": sorted(item.pk for item in equipment),
        "custom_equipment": listing.custom_equipment,
        "photo_ids": listing.photo_ids,
        "price_per_day": listing.price_per_day,
        "dates": sorted(
            item.date.isoformat()
            for item in listing.available_dates.all()
            if item.date >= today
        ),
        "description": listing.description,
    }
    await state.update_data(
        **original,
        original=original,
        district_id=area.district_id,
        district_name=area.district.name,
        microdistrict_name=area.name,
        equipment_names=[item.name for item in equipment],
    )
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
async def edit_field(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    assert callback.data is not None
    await state.update_data(before_edit=data)
    await EDIT_SCREENS[callback.data](message, state)


async def next_step(
    message: Message,
    state: FSMContext,
    screen: Callable[[Message, FSMContext], Awaitable[None]],
):
    if await state.get_value("mode") == "edit" or await state.get_value("before_edit"):
        await screens.confirmation(message, state)
    else:
        await screen(message, state)


@router.callback_query(CreateListing.district, F.data == "lend:listing:refresh")
@router.callback_query(CreateListing.microdistrict, F.data == "lend:listing:back")
async def show_districts(callback: CallbackQuery, message: Message, state: FSMContext):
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
):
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
):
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
):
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
async def set_bike_model(message: Message, state: FSMContext):
    try:
        model = validate_bike_model(message.text)
    except exceptions.InvalidBikeModel:
        await message.answer(texts.ERRORS[exceptions.InvalidBikeModel])
        return

    await state.update_data(bike_model=model)
    await next_step(message, state, screens.battery_count)


@router.message(CreateListing.battery_count)
async def set_battery_count(message: Message, state: FSMContext):
    try:
        count = parse_battery_count(message.text)
    except exceptions.InvalidBatteryCount:
        await message.answer(texts.ERRORS[exceptions.InvalidBatteryCount])
        return

    await state.update_data(battery_count=count)
    await next_step(message, state, screens.battery_capacity)


@router.message(CreateListing.battery_capacity)
async def set_battery_capacity(message: Message, state: FSMContext):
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
):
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
):
    await callback.answer()
    await screens.custom_equipment(message, state)


@router.message(CreateListing.custom_equipment)
async def set_custom_equipment(message: Message, state: FSMContext):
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
):
    await callback.answer()
    await state.update_data(custom_equipment="")
    await screens.equipment(message, state)


@router.callback_query(CreateListing.equipment, F.data == "lend:listing:equipment_done")
async def finish_equipment(
    callback: CallbackQuery, message: Message, state: FSMContext
):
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
):
    items = await collect_album() if collect_album else [message]
    incoming = [item.photo[-1].file_id for item in items if item.photo]
    if not incoming:
        await message.answer(texts.INVALID_PHOTO)
        return

    photos = await state.get_value("photo_ids", [])
    accepted = incoming[: 5 - len(photos)]
    await state.update_data(photo_ids=photos + accepted)
    await screens.photos(message, state, skipped=len(items) - len(accepted))


@router.callback_query(CreateListing.photos, RemovePhotoCallback.filter())
async def remove_photo(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: RemovePhotoCallback,
):
    photos = await state.get_value("photo_ids", [])
    index = callback_data.index
    if callback_data.count != len(photos) or index >= len(photos):
        await callback.answer(texts.STALE_PHOTO, show_alert=True)
        return

    await callback.answer()
    await state.update_data(photo_ids=photos[:index] + photos[index + 1 :])
    await screens.photos(message, state)


@router.callback_query(CreateListing.photos, F.data == "lend:listing:photos_done")
async def finish_photos(callback: CallbackQuery, message: Message, state: FSMContext):
    try:
        validate_photo_ids(await state.get_value("photo_ids", []))
    except exceptions.InvalidPhotoIds:
        await callback.answer(texts.MISSING_PHOTOS, show_alert=True)
        return

    await callback.answer()
    await next_step(message, state, screens.price_per_day)


@router.message(CreateListing.price_per_day)
async def set_price_per_day(message: Message, state: FSMContext):
    price = parse_price(message.text)
    if price is None:
        await message.answer(texts.INVALID_PRICE)
        return

    await state.update_data(price_per_day=price)
    await next_step(message, state, screens.dates)


@router.callback_query(CreateListing.price_per_day, F.data == "lend:listing:keep_price")
async def keep_price(callback: CallbackQuery, message: Message, state: FSMContext):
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
):
    if await handle_calendar(callback, message, state, callback_data):
        await next_step(message, state, screens.description)


@router.message(CreateListing.description)
async def set_description(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text:
        await message.answer(texts.INVALID_DESCRIPTION)
        return
    if len(text) > MAX_DESCRIPTION_LENGTH:
        await message.answer(texts.description_too_long(len(text)))
        return

    await state.update_data(description=text)
    await screens.confirmation(message, state)


@router.callback_query(
    CreateListing.description,
    F.data.in_({"lend:listing:skip", "lend:listing:keep"}),
)
async def description_choice(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    await callback.answer()
    if callback.data == "lend:listing:skip":
        await state.update_data(description="")
    await screens.confirmation(message, state)


@router.callback_query(
    StateFilter(CreateListing.confirmation, CreateListing.photos), F.data == "lend:listing:preview_photos"
)
async def preview_photos(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    try:
        await screens.preview_photos(message, data["photo_ids"])
    except TelegramBadRequest:
        await message.answer(
            "Не удалось показать фотографии. Проверь их в разделе «Фотографии»."
        )


def _area(data: dict) -> Microdistrict:
    area = Microdistrict.objects.filter(
        pk=data["microdistrict_id"], district_id=data["district_id"]
    ).first()
    if area is None:
        raise exceptions.MicrodistrictUnavailable
    return area


def _publish(user: User, data: dict) -> Listing | None:
    if data["mode"] == "edit":
        changes = {
            key: data[key] for key, old in data["original"].items() if data[key] != old
        }
        if not changes:
            return None
        if "microdistrict_id" in changes:
            changes.pop("microdistrict_id")
            changes["microdistrict"] = _area(data)
        if "dates" in changes:
            changes["dates"] = [date.fromisoformat(day) for day in changes["dates"]]
        return update_listing(
            user=user,
            listing_id=data["listing_id"],
            expected_updated_at=datetime.fromisoformat(data["expected_updated_at"]),
            **changes,
        )

    form: ListingForm = {
        "microdistrict": _area(data),
        "bike_model": data["bike_model"],
        "battery_count": data["battery_count"],
        "battery_capacity": data["battery_capacity"],
        "equipment_ids": data["equipment_ids"],
        "custom_equipment": data.get("custom_equipment", ""),
        "photo_ids": data["photo_ids"],
        "price_per_day": data["price_per_day"],
        "dates": [date.fromisoformat(day) for day in data["dates"]],
        "description": data.get("description", ""),
    }
    if data["mode"] == "refill":
        return recreate_listing(
            user=user,
            listing_id=data["listing_id"],
            expected_updated_at=datetime.fromisoformat(data["expected_updated_at"]),
            **form,
        )
    return create_listing(user=user, **form)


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
):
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


async def finish(message: Message, user: User, state: FSMContext, answer):
    data = await state.get_data()
    try:
        listing = await sync_to_async(_publish)(user, data)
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
async def go_back(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    current = await state.get_state()
    before = await state.get_value("before_edit")
    if before and current != CreateListing.custom_equipment.state:
        await state.set_data({**before, "active_message_id": message.message_id})
        await screens.confirmation(message, state)
        return
    if current in PREVIOUS_STEPS:
        await PREVIOUS_STEPS[current](message, state)


@router.callback_query(CreateListing.photos, F.data == "lend:listing:clear")
async def clear_photos(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    await state.update_data(photo_ids=[])
    await screens.photos(message, state)


@router.callback_query(CreateListing.confirmation, F.data == "lend:listing:fields")
async def fields(callback: CallbackQuery, message: Message):
    await callback.answer()
    await message.edit_reply_markup(reply_markup=keyboards.confirmation("preview", ""))


@router.callback_query(CreateListing.confirmation, F.data == "lend:listing:preview")
async def preview(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    await screens.confirmation(message, state)


@router.callback_query(CreateListing.battery_count, F.data.regexp("^lend:listing:count:([123]|Другое)$"))
async def choose_count(callback: CallbackQuery, message: Message, state: FSMContext):
    await callback.answer()
    value = callback.data.split(":")[-1]
    if value == "Другое":
        await message.edit_text("Введите количество аккумуляторов числом.", reply_markup=keyboards.navigation())
        return
    await state.update_data(battery_count=int(value))
    await next_step(message, state, screens.battery_capacity)
