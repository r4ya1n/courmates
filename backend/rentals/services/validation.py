from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import Field
from django.utils import timezone
from locations.models import Microdistrict

from rentals import exceptions
from rentals.models import Listing

MAX_LISTING_PHOTOS = 5


def validate_microdistrict(microdistrict: Microdistrict) -> None:
    if (
        not isinstance(microdistrict, Microdistrict)
        or not Microdistrict.objects.filter(
            pk=microdistrict.pk,
            is_active=True,
            district__is_active=True,
            district__city__is_active=True,
        ).exists()
    ):
        raise exceptions.MicrodistrictUnavailable(
            "Selected microdistrict is unavailable"
        )


def validate_price(price: int) -> None:
    # bool наследует int, но не является допустимой ценой.
    if type(price) is not int or price <= 0:
        raise exceptions.NonPositivePrice("Price must be a positive integer")


def validate_dates(dates: list[date]) -> list[date]:
    if not dates:
        raise exceptions.MissingDates("Please select at least one date")

    if not isinstance(dates, list) or any(type(day) is not date for day in dates):
        raise exceptions.InvalidDates("Expected a list of dates")

    today = timezone.localdate()
    if any(day < today for day in dates):
        raise exceptions.PastDates("Cannot select past dates")

    return sorted(set(dates))


def _validate_listing_field(
    name: str, value: str | int, error_type: type[exceptions.ListingError]
) -> None:
    field = Listing._meta.get_field(name)
    assert isinstance(field, Field)
    try:
        field.clean(value, None)
    except ValidationError as error:
        raise error_type(f"Invalid {name}") from error


def validate_bike_model(bike_model: object) -> str:
    if not isinstance(bike_model, str):
        raise exceptions.InvalidBikeModel("Bike model is required")

    value = bike_model.strip()
    _validate_listing_field("bike_model", value, exceptions.InvalidBikeModel)
    return value


def validate_battery_count(battery_count: object) -> int:
    if type(battery_count) is not int:
        raise exceptions.InvalidBatteryCount("Battery count must be an integer")

    _validate_listing_field(
        "battery_count", battery_count, exceptions.InvalidBatteryCount
    )
    return battery_count


def validate_battery_capacity(battery_capacity: object) -> str:
    if not isinstance(battery_capacity, str):
        raise exceptions.InvalidBatteryCapacity("Battery capacity is required")

    value = battery_capacity.strip()
    _validate_listing_field(
        "battery_capacity", value, exceptions.InvalidBatteryCapacity
    )
    return value


def validate_photo_ids(photo_ids: object) -> list[str]:
    if not isinstance(photo_ids, list) or not 1 <= len(photo_ids) <= MAX_LISTING_PHOTOS:
        raise exceptions.InvalidPhotoIds("Expected a list of one to five photos")

    result: list[str] = []
    for photo_id in photo_ids:
        value = photo_id.strip() if isinstance(photo_id, str) else ""
        if not value:
            raise exceptions.InvalidPhotoIds("Photo IDs must be non-empty strings")
        result.append(value)
    return result
