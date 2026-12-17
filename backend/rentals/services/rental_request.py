from datetime import date

from django.db import transaction
from django.utils import timezone
from locations.models import Microdistrict
from users.models import User

from rentals.choices import PublicationStatus
from rentals.models import RentalRequest, RentalRequestDate


def get_active_rental_request(
    user: User,
) -> RentalRequest | None:
    return (
        RentalRequest.objects
        .select_related("microdistrict")
        .prefetch_related("required_dates")
        .filter(
            author=user,
            status=PublicationStatus.ACTIVE,
        )
        .first()
    )
    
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

    if RentalRequest.objects.filter(
        author=user,
        status=PublicationStatus.ACTIVE,
    ).exists():
        raise ValueError("Active request must be only one")

    if not Microdistrict.objects.filter(
        pk=microdistrict.pk,
        is_active=True,
        district__is_active=True,
        district__city__is_active=True,
    ).exists():
        raise ValueError("Selected microdistrict isnt available")

    if preferred_price <= 0 or max_price <= 0:
        raise ValueError("Price must be positive")

    if preferred_price > max_price:
        raise ValueError(
            "The preferred price cannot greater than max price."
        )

    if not dates:
        raise ValueError("Plese select date")

    today = timezone.localdate()

    if any(day < today for day in dates):
        raise ValueError("Cannot select past dates")

    unique_dates = sorted(set(dates))

    rental_request = RentalRequest.objects.create(
        author=user,
        microdistrict=microdistrict,
        preferred_price=preferred_price,
        max_price=max_price,
        description=description.strip(),
        status=PublicationStatus.ACTIVE,
    )

    RentalRequestDate.objects.bulk_create(
        [
            RentalRequestDate(
                rental_request=rental_request,
                date=day,
            )
            for day in unique_dates
        ]
    )

    return rental_request