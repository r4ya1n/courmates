from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from locations.services import get_active_districts, get_active_microdistricts
from rentals.services.rental_request import get_rental_request
from users.models import User

from . import screens, texts
from .callbacks import LocationCallback
from .states import CreateRequest
from .validators import parse_price

router = Router()


@router.callback_query(F.data == "rent:rental_request:create")
async def start_creation(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    if await sync_to_async(get_rental_request)(user=user) is not None:
        await callback.answer("У тебя уже есть заявка.", show_alert=True)
        return

    districts = await sync_to_async(get_active_districts)()
    if not districts:
        await callback.answer(texts.NO_DISTRICTS, show_alert=True)
        return

    await callback.answer()
    await state.clear()
    await screens.districts(message, state, districts)


@router.callback_query(
    CreateRequest.microdistrict, F.data == "rent:rental_request:back:district"
)
@router.callback_query(CreateRequest.district, F.data == "rent:rental_request:refresh")
async def back_to_districts(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    districts = await sync_to_async(get_active_districts)()
    if not districts and callback.data == "rent:rental_request:refresh":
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


async def unavailable_district(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
    districts = await sync_to_async(get_active_districts)()
    await state.update_data(
        district_id=None, microdistrict_id=None, microdistrict_name=None
    )
    await screens.districts(message, state, districts)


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
        await unavailable_district(callback, message, state)
        return

    item = next((item for item in items if item.pk == callback_data.id), None)
    if item is None:
        await callback.answer("Микрорайон недоступен. Выбери другой.", show_alert=True)
        return

    await callback.answer()
    await state.update_data(microdistrict_id=item.pk, microdistrict_name=item.name)
    await screens.preferred_price(message, state, item.name)


@router.message(CreateRequest.preferred_price)
async def set_preferred_price(message: Message, state: FSMContext, bot: Bot):
    price = parse_price(message.text)
    if price is None:
        await message.answer(texts.INVALID_PRICE)
        return

    data = await state.get_data()
    if data.get("max_price") is not None and price > data["max_price"]:
        await state.update_data(max_price=None)
    await state.update_data(preferred_price=price)
    await screens.max_price(message, state, price, bot)


@router.callback_query(
    CreateRequest.preferred_price, F.data == "rent:rental_request:back:microdistrict"
)
async def back_to_microdistricts(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    data = await state.get_data()
    items = await sync_to_async(get_active_microdistricts)(data["district_id"])
    if not items:
        await unavailable_district(callback, message, state)
        return

    if not any(item.pk == data.get("microdistrict_id") for item in items):
        await state.update_data(microdistrict_id=None, microdistrict_name=None)

    await callback.answer()
    await screens.microdistricts(message, state, items)


@router.callback_query(
    CreateRequest.max_price, F.data == "rent:rental_request:back:preferred_price"
)
async def back_to_price(callback: CallbackQuery, message: Message, state: FSMContext):
    data = await state.get_data()
    await callback.answer()
    await screens.preferred_price(message, state, data["microdistrict_name"])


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
