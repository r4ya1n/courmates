from django.db.models import Exists, OuterRef
from django.utils import timezone

from rentals.models import ListingDate, RentalRequestDate, Response


def expire_pending(**filters):
    today = timezone.localdate()
    free = ListingDate.objects.filter(
        listing_id=OuterRef("listing_id"), date__gte=today
    )
    needed = RentalRequestDate.objects.filter(
        rental_request_id=OuterRef("rental_request_id"), date__gte=today
    )
    return (
        Response.objects.filter(status="pending", **filters)
        .filter(~Exists(free) | ~Exists(needed))
        .update(status="expired", updated_at=timezone.now())
    )
