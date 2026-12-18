from datetime import date, timedelta
from typing import Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

Action = Literal["week", "day", "ignore", "done"]

WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


class CalendarCallback(CallbackData, prefix="rent"):
    section: Literal["rental_request"] = "rental_request"
    kind: Literal["calendar"] = "calendar"
    action: Action
    value: str = "-"


def button(
    text: str,
    action: Action = "ignore",
    value: str = "-",
) -> InlineKeyboardButton:

    payload = CalendarCallback(
        action=action,
        value=value,
    )

    return InlineKeyboardButton(
        text=text,
        callback_data=payload.pack(),
    )


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def calendar_keyboard(
    week: date,
    today: date,
    selected: set[str],
) -> InlineKeyboardMarkup:

    monday = max(
        week_start(week),
        week_start(today),
    )

    sunday = monday + timedelta(days=6)

    previous = monday - timedelta(weeks=1)
    following = monday + timedelta(weeks=1)

    title = f"{monday:%d.%m} – {sunday:%d.%m}"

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
                button(title),
                button("›", "week", following.isoformat()),
            ],
            [button(label) for label in WEEKDAYS],
            days,
            [
                button(
                    f"Готово ({len(selected)})",
                    "done",
                )
            ],
            [
                InlineKeyboardButton(
                    text="← Назад",
                    callback_data="rent:rental_request:back",
                ),
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="rent:rental_request:cancel",
                ),
            ],
        ]
    )
