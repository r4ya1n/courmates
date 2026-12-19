from users.models import User

from rentals.choices import ListingStatus, RentalRequestStatus
from rentals.models import Listing, ListingEvent, RentalRequest

from .search import Card, match


def recipients(listing: Listing) -> list[tuple[User, Card]]:
    if listing.status != ListingStatus.ACTIVE:
        return []
    notified = ListingEvent.objects.filter(
        kind="match", listing=listing, publication=listing.publication
    ).values("user_id")
    requests = (
        RentalRequest.objects.filter(
            status=RentalRequestStatus.ACTIVE,
            author__notify_matches=True,
            author__telegram_id__isnull=False,
        )
        .exclude(author_id=listing.owner_id)
        .exclude(author_id__in=notified)
        .select_related("author", "microdistrict")
        .prefetch_related("required_dates")
    )
    results = []
    for request in requests:
        card = match(listing, request)
        if card.suitable:
            results.append((request.author, card))
    return results
