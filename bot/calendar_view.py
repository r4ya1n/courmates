from datetime import date, timedelta
from typing import Literal

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from django.utils import timezone

from bot.active_message import show_prompt
from bot.listing.calendar_view import CalendarCallback as ListingCalendar
from bot.rental_request.calendar_view import CalendarCallback as RentalCalendar

type Calendar = ListingCalendar | RentalCalendar
type Action = Literal["week", "day", "ignore", "done"]

WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def calendar_keyboard(
    calendar: type[Calendar], week: date, today: date, selected: set[str]
) -> InlineKeyboardMarkup:
    def button(
        text: str, action: Action = "ignore", value: str = "-"
    ) -> InlineKeyboardButton:
        payload = calendar(action=action, value=value)
        return InlineKeyboardButton(text=text, callback_data=payload.pack())

    prefix = "lend:listing" if calendar is ListingCalendar else "rent:rental_request"
    monday = max(week_start(week), week_start(today))
    sunday = monday + timedelta(days=6)
    previous = monday - timedelta(weeks=1)
    following = monday + timedelta(weeks=1)
    days = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        if day < today:
            days.append(button("—"))
            continue
        key = day.isoformat()
        label = f"✓{day.day}" if key in selected else str(day.day)
        days.append(button(label, "day", key))

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button("‹", "week", previous.isoformat())
                if monday > week_start(today)
                else button("·"),
                button(f"{monday:%d.%m} – {sunday:%d.%m}"),
                button("›", "week", following.isoformat()),
            ],
            [button(label) for label in WEEKDAYS],
            days,
            [button(f"Готово ({len(selected)})", "done")],
            [
                InlineKeyboardButton(text="← Назад", callback_data=f"{prefix}:back"),
                InlineKeyboardButton(
                    text="❌ Отмена", callback_data=f"{prefix}:cancel"
                ),
            ],
        ]
    )


async def show_calendar(
    message: Message,
    state: FSMContext,
    text: str,
    step: State,
    calendar: type[Calendar],
) -> None:
    data = await state.get_data()
    today = timezone.localdate()
    week = date.fromisoformat(data.get("calendar_week", today.isoformat()))
    week = max(week_start(week), week_start(today))
    selected = {day for day in data.get("dates", []) if day >= today.isoformat()}
    keyboard = calendar_keyboard(calendar, week, today, selected)
    await show_prompt(message, state, text, step, keyboard)
    await state.update_data(calendar_week=week.isoformat(), dates=sorted(selected))


async def handle_calendar(
    callback: CallbackQuery, message: Message, state: FSMContext, payload: Calendar
) -> bool:
    """Переход к следующему шагу разрешён только после подтверждения актуальных дат."""
    if payload.action == "ignore":
        await callback.answer()
        return False

    data = await state.get_data()
    today = timezone.localdate()
    week = date.fromisoformat(data["calendar_week"])
    selected = set(data["dates"])
    if week < week_start(today) or any(day < today.isoformat() for day in selected):
        selected = {day for day in selected if day >= today.isoformat()}
        week = max(week, week_start(today))
        await callback.answer(
            "Календарь обновлён. Проверь выбранные дни.", show_alert=True
        )
    elif payload.action == "done":
        if not selected:
            await callback.answer("Выбери хотя бы одну дату.", show_alert=True)
            return False
        await callback.answer()
        return True
    else:
        try:
            day = date.fromisoformat(payload.value)
        except ValueError:
            await callback.answer("Некорректная дата.")
            return False

        offset = (day - week).days
        if payload.action == "week":
            if offset not in (-7, 7) or day < week_start(today):
                await callback.answer()
                return False
            week = day
        elif offset not in range(7):
            await callback.answer()
            return False
        elif day < today:
            await callback.answer("Нельзя выбрать прошедшую дату.", show_alert=True)
        else:
            selected.symmetric_difference_update([day.isoformat()])
        if day >= today or payload.action == "week":
            await callback.answer()

    keyboard = calendar_keyboard(type(payload), week, today, selected)
    if keyboard != message.reply_markup:
        await message.edit_reply_markup(reply_markup=keyboard)
    await state.update_data(calendar_week=week.isoformat(), dates=sorted(selected))
    return False
