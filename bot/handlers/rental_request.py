from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from rentals.choices import RentalRequestStatus
from rentals.services.rental_request import get_rental_request
from users.models import User

from bot.keyboards.rental_request import rental_request_keyboard
from bot.texts.rental_request import rental_request_text

router = Router()


@router.callback_query(F.data == "rent:rental_request")
async def rental_request_handler(
    callback: CallbackQuery,
    user: User,
):
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    await callback.answer()

    rental_request = await sync_to_async(get_rental_request)(
        user=user,
    )

    status = RentalRequestStatus(rental_request.status) if rental_request else None

    await callback.message.edit_text(
        text=rental_request_text(rental_request),
        reply_markup=rental_request_keyboard(status),
    )
