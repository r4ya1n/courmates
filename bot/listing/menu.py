from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from rentals.exceptions import ListingError
from rentals.services.listing import activate_listing, get_listing, pause_listing
from users.models import User

from bot.active_message import reset_flow
from bot.texts.lend import IN_DEVELOPMENT

from . import screens, texts

router = Router()

ACTIONS = {
    "lend:listing:pause": pause_listing,
    "lend:listing:activate": activate_listing,
}


@router.callback_query(F.data == "lend:listing")
async def show_menu(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    await callback.answer()
    await screens.menu(message, user, state)


@router.callback_query(F.data == "lend:listing:details")
async def show_details(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    await callback.answer()
    listing = await sync_to_async(get_listing)(user=user)
    await screens.render_menu(message, listing, state, show_photo=False)


@router.callback_query(F.data.in_(ACTIONS))
async def change_status(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    assert callback.data is not None
    action = ACTIONS[callback.data]
    try:
        listing = await sync_to_async(action)(user=user)
    except ListingError as error:
        text = texts.ERRORS.get(type(error), "Не удалось изменить статус объявления.")
        await callback.answer(text, show_alert=True)
        await screens.menu(message, user, state)
    else:
        await callback.answer()
        await screens.render_menu(message, listing, state)


@router.callback_query(F.data == "lend:listing:cancel")
async def cancel(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
):
    await reset_flow(state, message.message_id)
    await callback.answer()
    await screens.menu(message, user, state)


@router.callback_query(F.data == "lend:listing:edit")
async def section_in_development(callback: CallbackQuery):
    await callback.answer(IN_DEVELOPMENT)
