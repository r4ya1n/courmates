from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from django.contrib.auth.hashers import make_password
from users.models import User


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")

        if tg_user is None or tg_user.is_bot:
            return await handler(event, data)

        profile = {
            "telegram_username": tg_user.username or "",
            "first_name": tg_user.first_name,
            "last_name": tg_user.last_name or "",
        }

        user, created = await User.objects.aupdate_or_create(
            telegram_id=tg_user.id,
            defaults=profile,
            create_defaults={
                **profile,
                "username": f"tg_{tg_user.id}",
                "password": make_password(None),
            },
        )

        data["user"] = user
        data["created"] = created

        return await handler(event, data)
