from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from rentals.choices import RentalRequestStatus
from rentals.services.rental_request import (
    activate_rental_request,
    get_rental_request,
    pause_rental_request,
)
from users.models import User

from bot.keyboards.rental_request import rental_request_keyboard
from bot.texts.rental_request import rental_request_text

router = Router()

ACTIONS = {
    "rent:rental_request:pause": pause_rental_request,
    "rent:rental_request:activate": activate_rental_request,
}

ERRORS = {
    "Rental request not found": "Заявка не найдена.",
    "Rental request is already paused": "Поиск уже приостановлен.",
    "Rental request is already active": "Поиск уже активен.",
    "Cannot select past dates": "Обнови график. В нём есть прошедшие даты.",
    "Please select at least one date": "Выбери хотя бы одну дату аренды.",
    "Selected microdistrict is unavailable": "Выбери другой микрорайон.",
    "Prices must be positive": "Укажи цены больше нуля.",
    "Preferred price cannot exceed maximum price": "Проверь максимальную цену.",
}


@router.callback_query(F.data.in_({"rent:rental_request", *ACTIONS}))
async def rental_request_handler(
    callback: CallbackQuery,
    user: User,
):
    message = callback.message

    if not isinstance(message, Message):
        await callback.answer()
        return

    action = ACTIONS.get(callback.data or "")

    try:
        if action:
            await sync_to_async(action)(user=user)

    except ValueError as error:
        text = ERRORS.get(
            str(error),
            "Не удалось изменить статус заявки.",
        )

        await callback.answer(
            text,
            show_alert=True,
        )

    else:
        await callback.answer()

    rental_request = await sync_to_async(get_rental_request)(
        user=user,
    )

    status = RentalRequestStatus(rental_request.status) if rental_request else None

    try:
        await message.edit_text(
            text=rental_request_text(rental_request),
            reply_markup=rental_request_keyboard(status),
        )

    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise
