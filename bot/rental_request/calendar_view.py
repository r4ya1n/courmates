from typing import Literal

from aiogram.filters.callback_data import CallbackData

Action = Literal["week", "day", "ignore", "done"]


class CalendarCallback(CallbackData, prefix="rent"):
    section: Literal["rental_request"] = "rental_request"
    kind: Literal["calendar"] = "calendar"
    action: Action
    value: str = "-"
