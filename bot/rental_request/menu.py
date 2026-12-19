from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from rentals.exceptions import RentalRequestError
from rentals.services.rental_request import (
    activate_rental_request,
    pause_rental_request,
)
from users.models import User

from bot.active_message import reset_flow

from . import screens, texts

router = Router()

ACTIONS = {
    "rent:rental_request:pause": pause_rental_request,
    "rent:rental_request:activate": activate_rental_request,
}


@router.callback_query(F.data == "rent:rental_request")
async def show_menu(callback: CallbackQuery, message: Message, user: User) -> None:
    await callback.answer()
    await screens.menu(message, user)


@router.callback_query(F.data.in_(ACTIONS))
async def change_status(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    assert callback.data is not None
    action = ACTIONS[callback.data]

    try:
        await sync_to_async(action)(user=user)
    except RentalRequestError as error:
        text = texts.ERRORS.get(type(error), "Не удалось изменить статус заявки.")
        await callback.answer(text, show_alert=True)
    else:
        await callback.answer()
        from bot.handlers.search import return_to_bike

        if action == activate_rental_request and await return_to_bike(
            message, state, user
        ):
            return

    await screens.menu(message, user)


@router.callback_query(F.data == "rent:rental_request:cancel")
async def cancel(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    await reset_flow(state, message.message_id)
    await callback.answer()
    await screens.menu(message, user)


@router.callback_query(F.data == "rent:rental_request:notify")
async def toggle_notifications(
    callback: CallbackQuery, message: Message, user: User
) -> None:
    user.notify_matches = not user.notify_matches
    await user.asave(update_fields=["notify_matches"])
    await callback.answer()
    await screens.menu(message, user)
