from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from locations.services import get_active_microdistricts
from rentals import exceptions
from rentals.services.listing import get_listing
from users.models import User

from bot.active_message import reset_flow

from . import screens, texts
from .callbacks import LocationCallback
from .states import CreateListing

router = Router()


@router.callback_query(
    StateFilter(None), F.data.in_({"lend:listing:create", "lend:listing:refill"})
)
async def start_creation(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    refill = callback.data == "lend:listing:refill"
    listing = await sync_to_async(get_listing)(user=user)
    if refill != (listing is not None):
        error = (
            exceptions.ListingNotFound if refill else exceptions.ListingAlreadyExists
        )
        await callback.answer(texts.ERRORS[error], show_alert=True)
        await screens.render_menu(message, listing)
        return

    await callback.answer()
    await reset_flow(state, message.message_id)
    await state.update_data(mode="refill" if refill else "create")
    if listing is not None:
        await state.update_data(
            listing_id=listing.pk, expected_updated_at=listing.updated_at.isoformat()
        )
    await screens.districts(message, state)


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
    await screens.bike_model(message, state)


@router.callback_query(CreateListing.bike_model, F.data == "lend:listing:back")
async def back_to_microdistricts(
    callback: CallbackQuery, message: Message, state: FSMContext
):
    data = await state.get_data()
    items = await sync_to_async(get_active_microdistricts)(data["district_id"])
    if not items:
        await callback.answer(texts.DISTRICT_UNAVAILABLE, show_alert=True)
        await screens.districts(message, state)
        return

    await callback.answer()
    await screens.microdistricts(message, state, items)
