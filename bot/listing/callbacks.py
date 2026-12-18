from typing import Literal

from aiogram.filters.callback_data import CallbackData
from pydantic import Field


class LocationCallback(CallbackData, prefix="lend"):
    section: Literal["listing"] = "listing"
    kind: Literal["district", "microdistrict"]
    id: int = Field(gt=0, lt=10**18)


class EquipmentCallback(CallbackData, prefix="lend"):
    section: Literal["listing"] = "listing"
    kind: Literal["equipment"] = "equipment"
    id: int = Field(gt=0, lt=10**18)
