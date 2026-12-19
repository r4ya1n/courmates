from django.db.models import Exists, OuterRef
from django.utils import timezone

from rentals.choices import ResponseStatus
from rentals.models import ListingDate, RentalRequestDate, Response


def expire_pending(**filters: object) -> int:
    today = timezone.localdate()
    available_dates = ListingDate.objects.filter(
        listing_id=OuterRef("listing_id"), date__gte=today
    )
    required_dates = RentalRequestDate.objects.filter(
        rental_request_id=OuterRef("rental_request_id"), date__gte=today
    )
    return (
        Response.objects.filter(status=ResponseStatus.PENDING, **filters)
        .filter(~Exists(available_dates) | ~Exists(required_dates))
        .update(status=ResponseStatus.EXPIRED, updated_at=timezone.now())
    )
