from datetime import date

from django.db import transaction
from django.utils import timezone
from locations.models import Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import RentalRequestStatus
from rentals.models import RentalRequest, RentalRequestDate


def get_rental_request(
    user: User,
) -> RentalRequest | None:

    return (
        RentalRequest.objects.select_related("microdistrict")
        .prefetch_related("required_dates")
        .filter(author=user)
        .first()
    )


def _validate_rental_request(
    *,
    microdistrict: Microdistrict,
    preferred_price: int,
    max_price: int,
    dates: list[date],
) -> list[date]:

    if not Microdistrict.objects.filter(
        pk=microdistrict.pk,
        is_active=True,
        district__is_active=True,
        district__city__is_active=True,
    ).exists():
        raise exceptions.MicrodistrictUnavailable(
            "Selected microdistrict is unavailable"
        )

    if preferred_price <= 0 or max_price <= 0:
        raise exceptions.NonPositivePrice("Prices must be positive")

    if preferred_price > max_price:
        raise exceptions.InvalidPriceRange(
            "Preferred price cannot exceed maximum price"
        )

    if not dates:
        raise exceptions.MissingDates("Please select at least one date")

    today = timezone.localdate()

    if any(day < today for day in dates):
        raise exceptions.PastDates("Cannot select past dates")

    return sorted(set(dates))


def _create_rental_request_dates(
    *,
    rental_request: RentalRequest,
    dates: list[date],
) -> None:

    RentalRequestDate.objects.bulk_create(
        [
            RentalRequestDate(
                rental_request=rental_request,
                date=day,
            )
            for day in dates
        ]
    )


def _get_rental_request_for_update(
    *,
    user: User,
) -> RentalRequest:

    rental_request = (
        RentalRequest.objects.select_for_update()
        .select_related("microdistrict")
        .filter(author=user)
        .first()
    )

    if rental_request is None:
        raise exceptions.RentalRequestNotFound("Rental request not found")

    return rental_request


@transaction.atomic
def create_rental_request(
    *,
    user: User,
    microdistrict: Microdistrict,
    preferred_price: int,
    max_price: int,
    dates: list[date],
    description: str = "",
) -> RentalRequest:

    if RentalRequest.objects.filter(author=user).exists():
        raise exceptions.RentalRequestAlreadyExists("You already have a rental request")

    unique_dates = _validate_rental_request(
        microdistrict=microdistrict,
        preferred_price=preferred_price,
        max_price=max_price,
        dates=dates,
    )

    rental_request = RentalRequest.objects.create(
        author=user,
        microdistrict=microdistrict,
        preferred_price=preferred_price,
        max_price=max_price,
        description=description.strip(),
        status=RentalRequestStatus.ACTIVE,
    )

    _create_rental_request_dates(
        rental_request=rental_request,
        dates=unique_dates,
    )

    return rental_request


@transaction.atomic
def update_rental_request(
    *,
    user: User,
    microdistrict: Microdistrict,
    preferred_price: int,
    max_price: int,
    dates: list[date],
    description: str,
) -> RentalRequest:

    rental_request = _get_rental_request_for_update(
        user=user,
    )

    unique_dates = _validate_rental_request(
        microdistrict=microdistrict,
        preferred_price=preferred_price,
        max_price=max_price,
        dates=dates,
    )

    rental_request.microdistrict = microdistrict
    rental_request.preferred_price = preferred_price
    rental_request.max_price = max_price
    rental_request.description = description.strip()

    rental_request.save(
        update_fields=[
            "microdistrict",
            "preferred_price",
            "max_price",
            "description",
            "updated_at",
        ]
    )

    rental_request.required_dates.all().delete()

    _create_rental_request_dates(
        rental_request=rental_request,
        dates=unique_dates,
    )

    return rental_request


@transaction.atomic
def activate_rental_request(
    *,
    user: User,
) -> RentalRequest:

    rental_request = _get_rental_request_for_update(
        user=user,
    )

    if rental_request.status != RentalRequestStatus.PAUSED:
        raise exceptions.RentalRequestAlreadyActive("Rental request is already active")

    dates = list(
        rental_request.required_dates.values_list(
            "date",
            flat=True,
        )
    )

    _validate_rental_request(
        microdistrict=rental_request.microdistrict,
        preferred_price=rental_request.preferred_price,
        max_price=rental_request.max_price,
        dates=dates,
    )

    rental_request.status = RentalRequestStatus.ACTIVE

    rental_request.save(update_fields=["status", "updated_at"])

    return rental_request


@transaction.atomic
def pause_rental_request(
    *,
    user: User,
) -> RentalRequest:

    rental_request = _get_rental_request_for_update(
        user=user,
    )

    if rental_request.status != RentalRequestStatus.ACTIVE:
        raise exceptions.RentalRequestAlreadyPaused("Rental request is already paused")

    rental_request.status = RentalRequestStatus.PAUSED

    rental_request.save(update_fields=["status", "updated_at"])

    return rental_request
