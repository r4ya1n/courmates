from collections.abc import Awaitable, Callable

from aiogram.fsm.context import FSMContext
from aiogram.types import Message

type Answer = Callable[[str], Awaitable[object]]

MAX_DESCRIPTION_LENGTH = 500


async def save_description(
    message: Message,
    state: FSMContext,
    invalid_text: str,
    too_long: Callable[[int], str],
) -> bool:
    text = (message.text or "").strip()
    if not text:
        await message.answer(invalid_text)
        return False
    if len(text) > MAX_DESCRIPTION_LENGTH:
        await message.answer(too_long(len(text)))
        return False
    await state.update_data(description=text)
    return True


async def restore_draft(message: Message, state: FSMContext) -> bool:
    before_edit = await state.get_value("before_edit")
    if not before_edit:
        return False
    await state.set_data({**before_edit, "active_message_id": message.message_id})
    return True
