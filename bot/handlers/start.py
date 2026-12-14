from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from users.models import User

router = Router()


@router.message(CommandStart())
async def start_handler(
    message: Message,
    user: User,
    created: bool,
):
    if created:
        await message.answer(
            f"Добро пожаловать, {user.first_name}!"
        )
    else:
        await message.answer(
            f"С возвращением, {user.first_name}!"
        )