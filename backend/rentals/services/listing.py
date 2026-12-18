from datetime import date

from django.db import transaction
from django.db.models import QuerySet
from locations.models import Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import ListingStatus
from rentals.models import Listing, ListingDate

from .equipment import validate_equipment_ids
from .validation import (
    validate_battery_capacity,
    validate_battery_count,
    validate_bike_model,
    validate_dates,
    validate_microdistrict,
    validate_photo_ids,
    validate_price,
)


def _listings_with_details() -> QuerySet[Listing]:
    return Listing.objects.select_related(
        "owner", "microdistrict__district__city"
    ).prefetch_related("available_dates", "equipment")


def get_listing(user: User) -> Listing | None:
    return _listings_with_details().filter(owner=user).first()


def _create_listing_dates(*, listing: Listing, dates: list[date]) -> None:
    ListingDate.objects.bulk_create(
        [ListingDate(listing=listing, date=day) for day in dates]
    )


@transaction.atomic
def create_listing(
    *,
    user: User,
    microdistrict: Microdistrict,
    bike_model: str,
    battery_count: int,
    battery_capacity: str,
    photo_ids: list[str],
    price_per_day: int,
    dates: list[date],
    equipment_ids: list[int] | None = None,
    custom_equipment: str = "",
    description: str = "",
) -> Listing:
    if Listing.objects.filter(owner=user).exists():
        raise exceptions.ListingAlreadyExists("You already have a listing")

    validate_microdistrict(microdistrict)
    validate_price(price_per_day)
    unique_dates = validate_dates(dates)
    equipment = validate_equipment_ids([] if equipment_ids is None else equipment_ids)
    if not isinstance(custom_equipment, str) or not isinstance(description, str):
        raise exceptions.ListingError("Custom equipment and description must be strings")

    listing = Listing.objects.create(
        owner=user,
        microdistrict=microdistrict,
        bike_model=validate_bike_model(bike_model),
        battery_count=validate_battery_count(battery_count),
        battery_capacity=validate_battery_capacity(battery_capacity),
        photo_ids=validate_photo_ids(photo_ids),
        price_per_day=price_per_day,
        custom_equipment=custom_equipment.strip(),
        description=description.strip(),
        status=ListingStatus.ACTIVE,
    )
    if equipment:
        listing.equipment.add(*equipment)
    _create_listing_dates(listing=listing, dates=unique_dates)

    return _listings_with_details().get(pk=listing.pk)
