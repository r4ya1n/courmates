from typing import Literal

from aiogram.filters.callback_data import CallbackData

Action = Literal["week", "day", "ignore", "done"]


class CalendarCallback(CallbackData, prefix="lend"):
    section: Literal["listing"] = "listing"
    kind: Literal["calendar"] = "calendar"
    action: Action
    value: str = "-"
