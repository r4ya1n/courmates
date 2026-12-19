import re

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from users.models import User

router = Router()
BACK = "← Назад"


class Phone(StatesGroup):
    waiting = State()


async def request_phone(
    callback: CallbackQuery, message: Message, state: FSMContext, role: str
) -> None:
    await callback.answer()
    await message.answer(
        "📱 Подтвердите номер телефона\n\n"
        "Бот покажет номер напарнику только после принятия отклика.",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="📱 Поделиться контактом", request_contact=True)],
                [KeyboardButton(text=BACK)],
            ],
            resize_keyboard=True,
            one_time_keyboard=True,
        ),
    )
    await state.update_data(phone_role=role, active_message_id=None)
    await state.set_state(Phone.waiting)
    await message.edit_reply_markup(reply_markup=None)


@router.message(Phone.waiting)
async def receive(message: Message, state: FSMContext, user: User) -> None:
    from bot.listing import create as owner
    from bot.rental_request import create as renter

    flow = owner if await state.get_value("phone_role") == "owner" else renter
    if message.text == BACK:
        await message.answer("Вернёмся к анкете.", reply_markup=ReplyKeyboardRemove())
        await flow.screens.confirmation(message, state)
        return
    contact = message.contact
    if (
        not contact
        or not message.from_user
        or contact.user_id != message.from_user.id
        or contact.user_id != user.telegram_id
        or not re.fullmatch(r"\+?[0-9]{7,15}", contact.phone_number)
    ):
        await message.answer(
            "Отправьте свой контакт кнопкой «📱 Поделиться контактом»."
        )
        return
    await User.objects.filter(pk=user.pk, phone="").aupdate(phone=contact.phone_number)
    await user.arefresh_from_db()
    prompt = await message.answer(
        "Телефон подтверждён.", reply_markup=ReplyKeyboardRemove()
    )
    await state.update_data(active_message_id=prompt.message_id)
    await state.set_state(None)
    await flow.finish(prompt, user, state, prompt.answer)
