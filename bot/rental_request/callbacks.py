from typing import Literal

from aiogram.filters.callback_data import CallbackData
from pydantic import Field


class LocationCallback(CallbackData, prefix="rent"):
    section: Literal["rental_request"] = "rental_request"
    kind: Literal["district", "microdistrict"]
    id: int = Field(gt=0, lt=10**18)
