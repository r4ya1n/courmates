from users.models import User

from rentals.choices import PublicationStatus
from rentals.models import RentalRequest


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