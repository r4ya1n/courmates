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


class RemovePhotoCallback(CallbackData, prefix="lend"):
    section: Literal["listing"] = "listing"
    kind: Literal["remove_photo"] = "remove_photo"
    index: int = Field(ge=0, lt=5)
    count: int = Field(ge=1, le=5)
