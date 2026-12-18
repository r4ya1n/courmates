from aiogram.types import Message

from . import keyboards, texts


async def menu(message: Message) -> None:
    await message.edit_text(texts.MENU, reply_markup=keyboards.menu())
