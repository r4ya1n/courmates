"""Offline Telegram updates through the real dispatcher and Django test database."""

from itertools import count
from unittest.mock import patch

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message, Update
from django.test import TestCase
from django.utils import timezone
from locations.models import City, District, Microdistrict
from rentals.models import Listing, RentalRequest, Response

from bot.main import build_dispatcher


class Scenario(TestCase):
    async def test_two_accounts(self):
        city = await City.objects.acreate(name="Пермь")
        district = await District.objects.acreate(city=city, name="Дзержинский")
        area = await Microdistrict.objects.acreate(
            district=district, name="Парковый", latitude=58, longitude=56
        )
        bot = Bot("123456:test")
        dp = build_dispatcher()
        sequence = count(1)
        screens = {}
        messages = []
        photo = [
            {"file_id": "cover", "file_unique_id": "test", "width": 50, "height": 50}
        ]

        async def send(session, method, **kwargs):
            if method.__api_method__ == "answerCallbackQuery":
                return True
            uid = method.chat_id
            if (
                uid == 2
                and "Новый отклик" in (getattr(method, "text", "") or "")
                and blocked
            ):
                raise TelegramForbiddenError(method=method, message="blocked")
            mid = getattr(method, "message_id", None) or next(sequence)
            text = (
                getattr(method, "text", None) or getattr(method, "caption", None) or ""
            )
            markup = getattr(method, "reply_markup", None)
            msg = Message(
                message_id=mid,
                date=timezone.now(),
                chat={"id": uid, "type": "private"},
                text=text,
                photo=photo if method.__api_method__ == "sendPhoto" else None,
            )
            messages.append((uid, text))
            if getattr(markup, "inline_keyboard", None):
                screens[uid] = (
                    msg,
                    [b.callback_data for row in markup.inline_keyboard for b in row],
                )
            return msg.as_(bot)

        async def event(uid, value, old=None):
            user = {"id": uid, "first_name": f"Участник {uid}", "is_bot": False}
            mid = next(sequence)
            if value.startswith("#"):
                msg, keys = old or screens[uid]
                action = next((k for k in keys if k and k.startswith(value[1:])), None)
                self.assertIsNotNone(action, (value, keys, messages[-2:]))
                update = Update(
                    update_id=mid,
                    callback_query={
                        "from": user,
                        "id": str(mid),
                        "message": msg,
                        "chat_instance": "chat",
                        "data": action,
                    },
                )
            else:
                payload = {"text": value}
                if value == "photo":
                    payload = {"photo": photo}
                if value == "phone":
                    payload = {
                        "contact": {
                            "user_id": uid,
                            "first_name": "Тест",
                            "phone_number": f"+7900000000{uid}",
                        }
                    }
                update = Update(
                    update_id=mid,
                    message={
                        "from": user,
                        "chat": {"id": uid, "type": "private"},
                        "message_id": mid,
                        "date": timezone.now(),
                        **payload,
                    },
                )
            await dp.feed_update(bot, update)

        blocked = False
        with patch.object(Bot, "__call__", send):
            for uid, role, section in [
                (1, "rent", "rental_request"),
                (2, "lend", "listing"),
            ]:
                prefix = f"#{role}:{section}"
                steps = [
                    "/start",
                    "#" + role,
                    prefix,
                    prefix + ":create",
                    prefix + f":district:{district.pk}",
                    prefix + f":microdistrict:{area.pk}",
                ]
                steps += (
                    ["400", "600"]
                    if uid == 1
                    else [
                        "Kugoo",
                        prefix + ":count:2",
                        "30 А·ч",
                        prefix + ":equipment_done",
                        "photo",
                        prefix + ":photos_done",
                        "500",
                    ]
                )
                steps += [
                    prefix + ":calendar:day:" + timezone.localdate().isoformat(),
                    prefix + ":calendar:done",
                    prefix + ":skip",
                    prefix + ":publish",
                    "phone",
                ]
                if uid == 1:
                    renter_steps = steps[3:]
                for value in steps:
                    await event(uid, value)
            self.assertEqual(await Listing.objects.acount(), 1)
            self.assertEqual(await RentalRequest.objects.acount(), 1)
            self.assertTrue(
                any("Найден подходящий" in t for u, t in messages if u == 1)
            )
            for value in ["/start", "#rent", "#rent:search", "#browse:fit"]:
                await event(1, value)
            old = screens[1]
            await event(1, "#browse:next")
            await event(1, "#apply:", old)
            self.assertEqual((await Response.objects.aget()).status, "pending")
            self.assertFalse(any("+7900" in text for _, text in messages))
            for value in [
                "/start",
                "#lend",
                "#lend:responses",
                "#box:lend:pending",
                "#act:lend:",
            ]:
                await event(2, value)
            self.assertEqual((await Response.objects.aget()).status, "accepted")
            for uid, other in [(1, 2), (2, 1)]:
                self.assertTrue(
                    any(f"+7900000000{other}" in t for u, t in messages if u == uid)
                )
            for value in [
                "/start",
                "#rent",
                "#rent:search",
                "#browse:all",
                "#apply:",
                *renter_steps,
            ]:
                await event(3, value)
            self.assertEqual(await Response.objects.acount(), 1)
            self.assertTrue(any(k.startswith("apply:") for k in screens[3][1]))
            blocked = True
            with self.assertLogs(level="WARNING"):
                await event(3, "#apply:")
            self.assertEqual(await Response.objects.acount(), 2)
            self.assertFalse(any("+79000000002" in t for u, t in messages if u == 3))
        await bot.session.close()
