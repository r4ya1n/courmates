from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from locations.services import (
    get_active_districts,
    get_active_microdistricts,
)
from rentals.choices import RentalRequestStatus
from rentals.services.rental_request import (
    activate_rental_request,
    get_rental_request,
    pause_rental_request,
)
from users.models import User

from bot.keyboards.rental_request import (
    rental_request_district_keyboard,
    rental_request_keyboard,
    rental_request_microdistrict_keyboard,
)
from bot.states.rental_request import RentalRequestStates
from bot.texts.rental_request import (
    RENTAL_REQUEST_DISTRICT_TEXT,
    rental_request_microdistrict_text,
    rental_request_text,
)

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


@router.callback_query(F.data == "rent:rental_request:create")
async def create_rental_request_handler(
    callback: CallbackQuery,
    user: User,
    state: FSMContext,
):
    message = callback.message

    if not isinstance(message, Message):
        await callback.answer()
        return

    rental_request = await sync_to_async(get_rental_request)(
        user=user,
    )

    if rental_request is not None:
        await callback.answer(
            "У тебя уже есть заявка.",
            show_alert=True,
        )
        return

    districts = await sync_to_async(get_active_districts)()

    if not districts:
        await callback.answer(
            "Пока нет доступных районов.",
            show_alert=True,
        )
        return

    await callback.answer()

    await state.clear()

    await state.set_state(RentalRequestStates.district)

    await message.edit_text(
        text=RENTAL_REQUEST_DISTRICT_TEXT,
        reply_markup=rental_request_district_keyboard(districts),
    )


@router.callback_query(F.data == "rent:rental_request:cancel")
async def cancel_rental_request_handler(
    callback: CallbackQuery,
    user: User,
    state: FSMContext,
):
    await state.clear()

    await rental_request_handler(
        callback=callback,
        user=user,
    )


@router.callback_query(
    RentalRequestStates.district,
    F.data.startswith("rent:rental_request:district:"),
)
async def select_district_handler(
    callback: CallbackQuery,
    state: FSMContext,
):
    message = callback.message

    if not isinstance(message, Message) or not callback.data:
        await callback.answer()
        return

    raw_id = callback.data.rsplit(":", 1)[-1]

    if not raw_id.isdecimal() or len(raw_id) > 18:
        await callback.answer(
            "Некорректный район.",
            show_alert=True,
        )
        return

    district_id = int(raw_id)

    microdistricts = await sync_to_async(get_active_microdistricts)(district_id)

    if not microdistricts:
        await callback.answer(
            "В этом районе нет доступных микрорайонов.",
            show_alert=True,
        )
        return

    await callback.answer()

    district_name = microdistricts[0].district.name

    await message.edit_text(
        text=rental_request_microdistrict_text(district_name),
        reply_markup=rental_request_microdistrict_keyboard(microdistricts),
    )

    await state.update_data(
        district_id=district_id,
        microdistrict_id=None,
    )

    await state.set_state(RentalRequestStates.microdistrict)
