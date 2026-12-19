from datetime import date, datetime, timedelta
from typing import NotRequired, TypedDict, Unpack

from django.db import transaction
from django.db.models import F, QuerySet
from django.db.models.functions import Greatest
from django.utils import timezone
from locations.models import Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import ListingStatus, ResponseStatus
from rentals.models import Listing, ListingDate, Response

from .equipment import validate_equipment_ids
from .expiry import expire_pending
from .validation import (
    validate_battery_capacity,
    validate_battery_count,
    validate_bike_model,
    validate_dates,
    validate_microdistrict,
    validate_photo_ids,
    validate_price,
)

REQUIRED_FIELDS = {
    "microdistrict",
    "bike_model",
    "battery_count",
    "battery_capacity",
    "photo_ids",
    "price_per_day",
    "dates",
}
EDITABLE_FIELDS = REQUIRED_FIELDS | {"equipment_ids", "custom_equipment", "description"}


class ListingForm(TypedDict):
    microdistrict: Microdistrict
    bike_model: str
    battery_count: int
    battery_capacity: str
    photo_ids: list[str]
    price_per_day: int
    dates: list[date]
    equipment_ids: NotRequired[list[int] | None]
    custom_equipment: NotRequired[str]
    description: NotRequired[str]


class ListingChanges(TypedDict, total=False):
    microdistrict: Microdistrict
    bike_model: str
    battery_count: int
    battery_capacity: str
    equipment_ids: list[int]
    custom_equipment: str
    photo_ids: list[str]
    price_per_day: int
    dates: list[date]
    description: str


def _clean_optional_text(value: str) -> str:
    if not isinstance(value, str):
        raise exceptions.ListingError(
            "Custom equipment and description must be strings"
        )
    return value.strip()


def listings_with_details() -> QuerySet[Listing]:
    return Listing.objects.select_related(
        "owner", "microdistrict__district__city"
    ).prefetch_related("available_dates", "equipment")


def get_listing(user: User) -> Listing | None:
    return listings_with_details().filter(owner=user).first()


def _create_listing_dates(*, listing: Listing, dates: list[date]) -> None:
    ListingDate.objects.bulk_create(
        [ListingDate(listing=listing, date=day) for day in dates]
    )


def _apply_details(listing: Listing, changes: ListingForm | ListingChanges) -> None:
    if "bike_model" in changes:
        listing.bike_model = validate_bike_model(changes["bike_model"])
    if "battery_count" in changes:
        listing.battery_count = validate_battery_count(changes["battery_count"])
    if "battery_capacity" in changes:
        listing.battery_capacity = validate_battery_capacity(
            changes["battery_capacity"]
        )
    if "photo_ids" in changes:
        listing.photo_ids = validate_photo_ids(changes["photo_ids"])
    if "custom_equipment" in changes:
        listing.custom_equipment = _clean_optional_text(changes["custom_equipment"])
    if "description" in changes:
        listing.description = _clean_optional_text(changes["description"])


def _publish_listing(listing: Listing, form: ListingForm) -> Listing:
    if not REQUIRED_FIELDS <= form.keys() <= EDITABLE_FIELDS:
        raise exceptions.ListingError("Expected a complete listing form")

    validate_microdistrict(form["microdistrict"])
    validate_price(form["price_per_day"])
    dates = validate_dates(form["dates"])
    equipment_ids = form.get("equipment_ids")
    equipment = validate_equipment_ids([] if equipment_ids is None else equipment_ids)

    # При повторной публикации пропущенные поля не должны остаться от старой.
    form.setdefault("custom_equipment", "")
    form.setdefault("description", "")
    listing.microdistrict = form["microdistrict"]
    listing.price_per_day = form["price_per_day"]
    _apply_details(listing, form)
    listing.status = ListingStatus.ACTIVE

    if listing.pk is None:
        listing.save(force_insert=True)
    else:
        Response.objects.filter(listing=listing, status=ResponseStatus.PENDING).update(
            status=ResponseStatus.EXPIRED, updated_at=timezone.now()
        )
        listing.publication += 1
        listing.published_at = timezone.now()
        # Не включаем updated_at в save: auto_now перезапишет уже занятую версию.
        listing.save(
            update_fields=[
                "publication",
                "published_at",
                "microdistrict",
                "bike_model",
                "battery_count",
                "battery_capacity",
                "photo_ids",
                "price_per_day",
                "custom_equipment",
                "description",
                "status",
            ]
        )
        ListingDate.objects.filter(listing=listing).delete()

    listing.equipment.set(equipment)
    _create_listing_dates(listing=listing, dates=dates)
    return listings_with_details().get(pk=listing.pk)


@transaction.atomic
def create_listing(*, user: User, **form: Unpack[ListingForm]) -> Listing:
    if Listing.objects.filter(owner=user).exists():
        raise exceptions.ListingAlreadyExists("You already have a listing")

    return _publish_listing(Listing(owner=user), form)


def _get_listing_for_update(
    *, user: User, listing_id: int, expected_updated_at: datetime
) -> Listing:
    if not isinstance(expected_updated_at, datetime) or timezone.is_naive(
        expected_updated_at
    ):
        raise exceptions.StaleListing("Expected a timezone-aware listing timestamp")

    owned = Listing.objects.filter(pk=listing_id, owner=user)
    # В SQLite сначала записываем версию, чтобы не повышать блокировку после чтения.
    updated_at = max(timezone.now(), expected_updated_at + timedelta(microseconds=1))
    if not owned.filter(updated_at=expected_updated_at).update(updated_at=updated_at):
        if not owned.exists():
            raise exceptions.ListingNotFound("Listing not found")
        raise exceptions.StaleListing("Listing has changed")

    return owned.get()


@transaction.atomic
def recreate_listing(
    *,
    user: User,
    listing_id: int,
    expected_updated_at: datetime,
    **form: Unpack[ListingForm],
) -> Listing:
    listing = _get_listing_for_update(
        user=user, listing_id=listing_id, expected_updated_at=expected_updated_at
    )
    return _publish_listing(listing, form)


@transaction.atomic
def update_listing(
    *,
    user: User,
    listing_id: int,
    expected_updated_at: datetime,
    **changes: Unpack[ListingChanges],
) -> Listing:
    if not changes or changes.keys() - EDITABLE_FIELDS:
        raise exceptions.ListingError("Expected editable listing fields")

    listing = _get_listing_for_update(
        user=user, listing_id=listing_id, expected_updated_at=expected_updated_at
    )
    if "microdistrict" in changes:
        validate_microdistrict(changes["microdistrict"])
        listing.microdistrict = changes["microdistrict"]
    _apply_details(listing, changes)
    if "price_per_day" in changes:
        validate_price(changes["price_per_day"])
        listing.price_per_day = changes["price_per_day"]

    fields = changes.keys() - {"equipment_ids", "dates"}
    if fields:
        listing.save(update_fields=fields)
    if "equipment_ids" in changes:
        listing.equipment.set(validate_equipment_ids(changes["equipment_ids"]))
    if "dates" in changes:
        expire_pending(listing=listing)
        dates = validate_dates(changes["dates"])
        ListingDate.objects.filter(listing=listing).delete()
        _create_listing_dates(listing=listing, dates=dates)

    return listings_with_details().get(pk=listing.pk)


def update_listing_dates(
    *,
    user: User,
    listing_id: int,
    expected_updated_at: datetime,
    dates: list[date],
) -> Listing:
    return update_listing(
        user=user,
        listing_id=listing_id,
        expected_updated_at=expected_updated_at,
        dates=dates,
    )


def _get_listing_for_status_change(*, user: User, target: ListingStatus) -> Listing:
    owned = Listing.objects.filter(owner=user)
    # Условная запись резервирует переход до проверки дат. При ошибке транзакция откатится.
    next_version = Greatest(F("updated_at") + timedelta(microseconds=1), timezone.now())
    if not owned.exclude(status=target).update(updated_at=next_version):
        if not owned.exists():
            raise exceptions.ListingNotFound("Listing not found")
        if target == ListingStatus.PAUSED:
            raise exceptions.ListingAlreadyPaused("Listing is already paused")
        raise exceptions.ListingAlreadyActive("Listing is already active")

    return listings_with_details().get(owner=user)


@transaction.atomic
def pause_listing(*, user: User) -> Listing:
    listing = _get_listing_for_status_change(user=user, target=ListingStatus.PAUSED)
    listing.status = ListingStatus.PAUSED
    listing.save(update_fields=["status"])
    return listing


@transaction.atomic
def activate_listing(*, user: User) -> Listing:
    listing = _get_listing_for_status_change(user=user, target=ListingStatus.ACTIVE)
    validate_microdistrict(listing.microdistrict)

    today = timezone.localdate()
    if not any(day.date >= today for day in listing.available_dates.all()):
        raise exceptions.MissingDates("Listing has no current or future dates")

    listing.status = ListingStatus.ACTIVE
    listing.save(update_fields=["status"])
    return listing
