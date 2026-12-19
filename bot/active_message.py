from typing import Literal

from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message


async def is_active_message(callback: CallbackQuery, state: FSMContext) -> bool:
    active_id = await state.get_value("active_message_id")
    if isinstance(callback.message, Message):
        if callback.message.message_id == active_id:
            return True
        # Старые карточки и уведомления работают после смены экрана.
        # Версию публикации проверяет обработчик.
        if (callback.data or "").startswith(("photos:", "apply:", "open:")):
            return True
    if active_id is None:
        await callback.answer("Меню устарело. Отправь /start, чтобы открыть новое.")
    else:
        await callback.answer("Эти кнопки устарели. Используй последнюю клавиатуру.")
    return False


async def reset_flow(state: FSMContext, message_id: int) -> None:
    await state.set_state(None)
    await state.set_data({"active_message_id": message_id})


async def send_screen(
    message: Message,
    state: FSMContext,
    text: str,
    keyboard: InlineKeyboardMarkup,
    step: State | None,
) -> None:
    previous_id = await state.get_value("active_message_id")
    old_buttons = await state.get_value("old_buttons")
    prompt = await message.answer(text, reply_markup=keyboard)
    if step is None:
        await reset_flow(state, prompt.message_id)
    else:
        await state.update_data(active_message_id=prompt.message_id)
        await state.set_state(step)

    if previous_id is None:
        return

    assert message.bot is not None
    try:
        await message.bot.edit_message_reply_markup(
            chat_id=message.chat.id, message_id=previous_id, reply_markup=old_buttons
        )
    except TelegramBadRequest as error:
        ignored = (
            "message to edit not found",
            "message is not modified",
            "message can't be edited",
        )
        if not any(reason in error.message for reason in ignored):
            raise


async def callback_message(
    callback: CallbackQuery,
) -> dict[str, Message] | Literal[False]:
    if isinstance(callback.message, Message):
        return {"message": callback.message}
    await callback.answer()
    return False


async def show_prompt(
    message: Message,
    state: FSMContext,
    text: str,
    step: State,
    keyboard: InlineKeyboardMarkup,
) -> None:
    previous_id = await state.get_value("active_message_id")

    if message.message_id == previous_id and not message.photo:
        await message.edit_text(text, reply_markup=keyboard)
        await state.set_state(step)
        return

    await send_screen(message, state, text, keyboard, step)
