from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone
from users.models import User

from rentals.choices import (
    ListingStatus,
    RentalRequestStatus,
    ResponseInitiator,
    ResponseStatus,
)
from rentals.models import Response

from .expiry import expire_pending
from .rental_request import get_rental_request
from .search import available_listings, current_days, match

TRANSITIONS = {
    ("lend", "accept"): ResponseStatus.ACCEPTED,
    ("lend", "reject"): ResponseStatus.REJECTED,
    ("rent", "cancel"): ResponseStatus.CANCELLED,
}


class ResponseError(ValueError):
    pass


def scoped(user: User, role: str) -> QuerySet[Response]:
    query = (
        Response.objects.filter(initiator=ResponseInitiator.RENTER)
        .select_related(
            "listing__owner",
            "listing__microdistrict__district",
            "rental_request__author",
            "rental_request__microdistrict",
        )
        .prefetch_related(
            "listing__equipment",
            "listing__available_dates",
            "rental_request__required_dates",
        )
    )
    if role == "rent":
        return query.filter(rental_request__author=user)
    if role == "lend":
        return query.filter(listing__owner=user)
    raise ResponseError("Неизвестная роль.")


def inbox(user: User, role: str) -> dict[str, list[Response]]:
    query = scoped(user, role)
    expire_pending(pk__in=query.values("pk"))
    groups = {ResponseStatus.PENDING: [], ResponseStatus.ACCEPTED: [], "archive": []}
    for item in query.order_by("-created_at", "-pk"):
        archived = item.owner_archived if role == "lend" else item.renter_archived
        group = item.status if not archived and item.status in groups else "archive"
        groups[group].append(item)
    return groups


@transaction.atomic
def apply(user: User, key: str) -> Response:
    listing = available_listings(user).filter(pk=int(key.split(":")[0])).first()
    request = get_rental_request(user)
    if not listing or match(listing, request).key != key:
        raise ResponseError("Объявление изменилось. Откройте его заново.")
    if (
        not request
        or request.status != RentalRequestStatus.ACTIVE
        or not current_days(request.required_dates)
    ):
        raise ResponseError("Нужна активная заявка с актуальными датами.")
    if not user.phone or not listing.owner.phone:
        raise ResponseError(
            "Для обмена контактами оба участника должны подтвердить телефон."
        )
    try:
        item = Response.objects.create(
            listing=listing,
            publication=listing.publication,
            rental_request=request,
            initiator=ResponseInitiator.RENTER,
        )
    except IntegrityError as error:
        raise ResponseError("Повторный отклик на эту публикацию недоступен.") from error
    return scoped(user, "rent").get(pk=item.pk)


def change(user: User, role: str, pk: int, action: str) -> Response:
    query = scoped(user, role).filter(pk=pk)
    # Истечение срока сохраняется даже при отказе в запрошенном действии.
    expire_pending(pk__in=query.values("pk"))
    with transaction.atomic():
        item = query.select_for_update().first()
        if not item:
            raise ResponseError("Отклик недоступен.")
        if action in ("archive", "restore") and item.status == ResponseStatus.ACCEPTED:
            field = "owner_archived" if role == "lend" else "renter_archived"
            query.update(**{field: action == "archive"})
        else:
            target = TRANSITIONS.get((role, action))
            if (
                not target
                or item.status != ResponseStatus.PENDING
                or item.publication != item.listing.publication
            ):
                raise ResponseError("Действие недоступно.")
            if target == ResponseStatus.ACCEPTED and (
                item.listing.status != ListingStatus.ACTIVE
                or item.rental_request.status != RentalRequestStatus.ACTIVE
            ):
                raise ResponseError("Для принятия обе публикации должны быть активны.")
            # В SQLite select_for_update не блокирует строку.
            if not query.filter(status=ResponseStatus.PENDING).update(
                status=target, updated_at=timezone.now()
            ):
                raise ResponseError("Статус уже изменился.")
        return query.get()
