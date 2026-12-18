from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import Message
from asgiref.sync import sync_to_async
from locations.models import District, Microdistrict
from locations.services import get_active_districts, get_active_microdistricts
from rentals.choices import RentalRequestStatus
from rentals.services.rental_request import get_rental_request
from users.models import User

from . import keyboards, texts
from .states import CreateRequest


async def menu(message: Message, user: User):
    request = await sync_to_async(get_rental_request)(user=user)
    status = RentalRequestStatus(request.status) if request else None
    try:
        await message.edit_text(
            texts.menu(request), reply_markup=keyboards.menu(status)
        )
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


async def districts(
    message: Message, state: FSMContext, items: list[District] | None = None
):
    if items is None:
        items = await sync_to_async(get_active_districts)()
    text = texts.DISTRICTS if items else texts.NO_DISTRICTS
    await message.edit_text(text, reply_markup=keyboards.districts(items))
    await state.set_state(CreateRequest.district)


async def unavailable_district(message: Message, state: FSMContext):
    await districts(message, state)
    await state.update_data(
        district_id=None, microdistrict_id=None, microdistrict_name=None
    )


async def microdistricts(
    message: Message, state: FSMContext, items: list[Microdistrict] | None = None
) -> str | None:
    if items is None:
        data = await state.get_data()
        items = await sync_to_async(get_active_microdistricts)(data["district_id"])
        if not items:
            await unavailable_district(message, state)
            return texts.DISTRICT_UNAVAILABLE

        if not any(item.pk == data.get("microdistrict_id") for item in items):
            await state.update_data(microdistrict_id=None, microdistrict_name=None)

    district = items[0].district
    await message.edit_text(
        texts.microdistricts(district.name),
        reply_markup=keyboards.microdistricts(items),
    )
    await state.set_state(CreateRequest.microdistrict)


async def preferred_price(message: Message, state: FSMContext):
    data = await state.get_data()
    await message.edit_text(
        texts.preferred_price(data["microdistrict_name"]),
        reply_markup=keyboards.navigation(),
    )
    await state.update_data(price_message_id=message.message_id)
    await state.set_state(CreateRequest.preferred_price)


async def max_price(message: Message, state: FSMContext):
    data = await state.get_data()
    text = texts.max_price(data["preferred_price"])
    await show_prompt(message, state, text, CreateRequest.max_price)


async def dates(message: Message, state: FSMContext):
    data = await state.get_data()
    text = texts.dates(data["preferred_price"], data["max_price"])
    await show_prompt(message, state, text, CreateRequest.dates)


async def show_prompt(message: Message, state: FSMContext, text: str, step: State):
    previous_id = (await state.get_data())["price_message_id"]
    keyboard = keyboards.navigation()

    if message.message_id == previous_id:
        await message.edit_text(text, reply_markup=keyboard)
        await state.set_state(step)
        return

    prompt = await message.answer(text, reply_markup=keyboard)
    await state.update_data(price_message_id=prompt.message_id)
    await state.set_state(step)
    assert message.bot is not None
    await remove_keyboard(message.bot, message.chat.id, previous_id)


async def remove_keyboard(bot: Bot, chat_id: int, message_id: int):
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest as error:
        ignored = ("message to edit not found", "message is not modified")
        if not any(reason in error.message for reason in ignored):
            raise
