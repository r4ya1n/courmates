from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from asgiref.sync import sync_to_async
from locations.models import District, Microdistrict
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


async def districts(message: Message, state: FSMContext, items: list[District]):
    text = texts.DISTRICTS if items else texts.NO_DISTRICTS
    await message.edit_text(text, reply_markup=keyboards.districts(items))
    await state.set_state(CreateRequest.district)


async def microdistricts(
    message: Message, state: FSMContext, items: list[Microdistrict]
):
    district = items[0].district
    await message.edit_text(
        texts.microdistricts(district.name),
        reply_markup=keyboards.microdistricts(items),
    )
    await state.set_state(CreateRequest.microdistrict)


async def preferred_price(message: Message, state: FSMContext, name: str):
    await message.edit_text(
        texts.preferred_price(name),
        reply_markup=keyboards.navigation("microdistrict"),
    )
    await state.update_data(price_message_id=message.message_id)
    await state.set_state(CreateRequest.preferred_price)


async def max_price(message: Message, state: FSMContext, price: int, bot: Bot):
    data = await state.get_data()
    prompt = await message.answer(
        texts.max_price(price),
        reply_markup=keyboards.navigation("preferred_price"),
    )
    await state.update_data(price_message_id=prompt.message_id)
    await state.set_state(CreateRequest.max_price)
    await remove_keyboard(bot, message.chat.id, data["price_message_id"])


async def remove_keyboard(bot: Bot, chat_id: int, message_id: int):
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest as error:
        ignored = ("message to edit not found", "message is not modified")
        if not any(reason in error.message for reason in ignored):
            raise
