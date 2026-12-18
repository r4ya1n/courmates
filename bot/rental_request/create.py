from datetime import date

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from locations.models import Microdistrict
from locations.services import get_active_districts, get_active_microdistricts
from rentals import exceptions
from rentals.services.rental_request import (
    create_rental_request,
    get_rental_request,
    update_rental_request,
)
from users.models import User

from bot.active_message import reset_flow
from bot.validators import parse_price

from . import screens, texts
from .calendar_view import CalendarCallback, week_start
from .callbacks import LocationCallback
from .states import CreateRequest
from .validators import MAX_DESCRIPTION_LENGTH

router = Router()

PREVIOUS_STEPS = {
    CreateRequest.microdistrict.state: screens.districts,
    CreateRequest.preferred_price.state: screens.microdistricts,
    CreateRequest.max_price.state: screens.preferred_price,
    CreateRequest.dates.state: screens.max_price,
    CreateRequest.description.state: screens.dates,
    CreateRequest.confirmation.state: screens.description,
}


START_MODES = {
    "rent:rental_request:create": "create",
    "rent:rental_request:edit": "edit",
    "rent:rental_request:refill": "refill",
}


@router.callback_query(StateFilter(None), F.data.in_(START_MODES))
async def start_creation(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    assert callback.data is not None
    mode = START_MODES[callback.data]
    request = await sync_to_async(get_rental_request)(user=user)
    if mode == "create" and request is not None:
        await callback.answer(
            texts.ERRORS[exceptions.RentalRequestAlreadyExists], show_alert=True
        )
        await screens.menu(message, user)
        return
    if mode != "create" and request is None:
        await callback.answer(
            texts.ERRORS[exceptions.RentalRequestNotFound], show_alert=True
        )
        await screens.menu(message, user)
        return

    if mode != "edit":
        districts = await sync_to_async(get_active_districts)()
        if not districts:
            await callback.answer(texts.NO_DISTRICTS, show_alert=True)
            return
        await callback.answer()
        await reset_flow(state, message.message_id)
        await state.update_data(mode=mode)
        await screens.districts(message, state, districts)
        return

    assert request is not None
    today = timezone.localdate()
    days = [item.date for item in request.required_dates.all()]
    dates = [day.isoformat() for day in days if day >= today]
    if len(days) != len(dates):
        await callback.answer("Прошедшие даты убраны из черновика.", show_alert=True)
    else:
        await callback.answer()
    await reset_flow(state, message.message_id)
    await state.update_data(
        mode="edit",
        district_id=request.microdistrict.district_id,
        microdistrict_id=request.microdistrict.pk,
        microdistrict_name=request.microdistrict.name,
        preferred_price=request.preferred_price,
        max_price=request.max_price,
        dates=dates,
        description=request.description,
    )
    await screens.confirmation(message, state)


EDIT_SCREENS = {
    "rent:rental_request:edit:location": screens.districts,
    "rent:rental_request:edit:preferred_price": screens.preferred_price,
    "rent:rental_request:edit:max_price": screens.max_price,
    "rent:rental_request:edit:dates": screens.dates,
    "rent:rental_request:edit:description": screens.description,
}


@router.callback_query(CreateRequest.confirmation, F.data.in_(EDIT_SCREENS))
async def edit_field(callback: CallbackQuery, message: Message, state: FSMContext):
    data = await state.get_data()
    await callback.answer()
    if data.get("mode") != "edit":
        return

    assert callback.data is not None
    await state.update_data(before_edit=data)
    await EDIT_SCREENS[callback.data](message, state)


@router.callback_query(CreateRequest.district, F.data == "rent:rental_request:refresh")
async def refresh_districts(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    districts = await sync_to_async(get_active_districts)()
    if not districts:
        await callback.answer(texts.NO_DISTRICTS, show_alert=True)
        return

    await callback.answer()
    await screens.districts(message, state, districts)


@router.callback_query(
    CreateRequest.district, LocationCallback.filter(F.kind == "district")
)
async def select_district(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: LocationCallback,
):
    district_id = callback_data.id
    items = await sync_to_async(get_active_microdistricts)(district_id)
    if not items:
        await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
        return

    data = await state.get_data()
    if data.get("district_id") != district_id:
        await state.update_data(
            district_id=district_id, microdistrict_id=None, microdistrict_name=None
        )

    await callback.answer()
    await screens.microdistricts(message, state, items)


@router.callback_query(
    CreateRequest.microdistrict, LocationCallback.filter(F.kind == "microdistrict")
)
async def select_microdistrict(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: LocationCallback,
):
    data = await state.get_data()
    items = await sync_to_async(get_active_microdistricts)(data["district_id"])
    if not items:
        await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
        await screens.unavailable_district(message, state)
        return

    item = next((item for item in items if item.pk == callback_data.id), None)
    if item is None:
        await callback.answer("Микрорайон недоступен. Выбери другой.", show_alert=True)
        return

    await callback.answer()
    await state.update_data(microdistrict_id=item.pk, microdistrict_name=item.name)
    if data.get("mode") == "edit":
        await screens.confirmation(message, state)
    else:
        await screens.preferred_price(message, state)


@router.message(CreateRequest.preferred_price)
@router.message(CreateRequest.max_price)
async def set_price(message: Message, state: FSMContext):
    price = parse_price(message.text)
    if price is None:
        await message.answer(texts.INVALID_PRICE)
        return

    data = await state.get_data()
    current_state = await state.get_state()

    if current_state == CreateRequest.preferred_price.state:
        maximum = data.get("max_price")
        if maximum is not None and price > maximum:
            maximum = None
        await state.update_data(preferred_price=price, max_price=maximum)
        if data.get("mode") == "edit" and maximum is not None:
            await screens.confirmation(message, state)
        else:
            await screens.max_price(message, state)
        return

    if price < data["preferred_price"]:
        await message.answer(texts.INVALID_MAX_PRICE)
        return

    await state.update_data(max_price=price)
    if data.get("mode") == "edit":
        await screens.confirmation(message, state)
    else:
        await screens.dates(message, state)


@router.callback_query(CreateRequest.dates, CalendarCallback.filter())
async def select_dates(
    callback: CallbackQuery,
    message: Message,
    state: FSMContext,
    callback_data: CalendarCallback,
):
    action = callback_data.action
    data = await state.get_data()
    if action == "ignore":
        await callback.answer()
        return

    today = timezone.localdate()
    selected = set(data["dates"])
    if action == "done":
        if not selected:
            await callback.answer(
                texts.ERRORS[exceptions.MissingDates], show_alert=True
            )
            return
        if min(selected) < today.isoformat():
            await callback.answer(texts.ERRORS[exceptions.PastDates], show_alert=True)
            await screens.dates(message, state)
            return
        await callback.answer()
        if data.get("mode") == "edit":
            await screens.confirmation(message, state)
        else:
            await screens.description(message, state)
        return

    try:
        day = date.fromisoformat(callback_data.value)
    except ValueError:
        await callback.answer("Некорректная дата.")
        return

    current = week_start(date.fromisoformat(data["calendar_week"]))
    offset = (day - current).days
    if action == "week":
        if offset not in (-7, 7) or day < week_start(today):
            await callback.answer()
            return
    elif offset not in range(7):
        await callback.answer()
        return
    elif day < today:
        await callback.answer(texts.ERRORS[exceptions.PastDates], show_alert=True)
        await screens.dates(message, state)
        return

    await callback.answer()
    if action == "day":
        selected.symmetric_difference_update([day.isoformat()])
    await screens.dates(message, state, week=week_start(day), selected=selected)


@router.message(CreateRequest.description)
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
    CreateRequest.description,
    F.data.in_({"rent:rental_request:skip", "rent:rental_request:keep"}),
)
async def description_choice(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    await callback.answer()
    if callback.data == "rent:rental_request:skip":
        await state.update_data(description="")

    await screens.confirmation(message, state)


SAVE_ERROR_SCREENS = {
    exceptions.MicrodistrictUnavailable: screens.microdistricts,
    exceptions.NonPositivePrice: screens.preferred_price,
    exceptions.InvalidPriceRange: screens.max_price,
    exceptions.MissingDates: screens.dates,
    exceptions.PastDates: screens.dates,
}


SAVE_ACTIONS = {"rent:rental_request:publish", "rent:rental_request:save"}


@router.callback_query(CreateRequest.confirmation, F.data.in_(SAVE_ACTIONS))
async def publish(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    data = await state.get_data()
    updating = data.get("mode") in ("edit", "refill")
    if updating != (callback.data == "rent:rental_request:save"):
        await callback.answer("Эта кнопка устарела.")
        return
    save = update_rental_request if updating else create_rental_request
    try:
        microdistrict = await Microdistrict.objects.filter(
            pk=data["microdistrict_id"], district_id=data["district_id"]
        ).afirst()
        if microdistrict is None:
            raise exceptions.MicrodistrictUnavailable

        await sync_to_async(save)(
            user=user,
            microdistrict=microdistrict,
            preferred_price=data["preferred_price"],
            max_price=data["max_price"],
            dates=[date.fromisoformat(day) for day in data["dates"]],
            description=data["description"],
        )
    except (
        exceptions.RentalRequestAlreadyExists,
        exceptions.RentalRequestNotFound,
    ) as error:
        await callback.answer(texts.ERRORS[type(error)], show_alert=True)
    except exceptions.RentalRequestError as error:
        await callback.answer(texts.ERRORS[type(error)], show_alert=True)
        if data.get("mode") == "edit":
            await state.update_data(before_edit=data)
        await SAVE_ERROR_SCREENS[type(error)](message, state)
        return
    else:
        await callback.answer(
            "✅ Изменения сохранены!" if updating else "✅ Заявка опубликована!"
        )

    await reset_flow(state, message.message_id)
    await screens.menu(message, user)


@router.callback_query(F.data.in_(SAVE_ACTIONS))
async def stale_publish(callback: CallbackQuery):
    await callback.answer("Эта кнопка устарела.")


@router.callback_query(F.data == "rent:rental_request:back")
async def go_back(callback: CallbackQuery, message: Message, state: FSMContext):
    current_state = await state.get_state()
    before_edit = await state.get_value("before_edit")
    if before_edit and current_state != CreateRequest.microdistrict.state:
        before_edit["active_message_id"] = message.message_id
        await state.set_data(before_edit)
        await screens.confirmation(message, state)
        await callback.answer()
        return

    previous_screen = PREVIOUS_STEPS.get(current_state)
    if previous_screen is None:
        await callback.answer("Нельзя вернуться назад.")
        return

    alert = await previous_screen(message, state)
    if alert:
        await callback.answer(alert, show_alert=True)
    else:
        await callback.answer()


@router.callback_query(
    CreateRequest.district, F.data.startswith("rent:rental_request:district:")
)
async def invalid_district(callback: CallbackQuery):
    await callback.answer("Некорректный район.", show_alert=True)


@router.callback_query(
    CreateRequest.microdistrict, F.data.startswith("rent:rental_request:microdistrict:")
)
async def invalid_microdistrict(callback: CallbackQuery):
    await callback.answer("Микрорайон недоступен. Выбери другой.", show_alert=True)
