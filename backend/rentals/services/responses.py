from django.db import IntegrityError, transaction
from django.utils import timezone

from rentals.models import Response

from .expiry import expire_pending
from .rental_request import get_rental_request
from .search import available_listings, current_days, match


class ResponseError(ValueError):
    pass


def scoped(user, role):
    query = (
        Response.objects.filter(initiator="renter")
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


def inbox(user, role):
    expire_pending(pk__in=scoped(user, role).values("pk"))
    groups = {"pending": [], "accepted": [], "archive": []}
    for item in scoped(user, role).order_by("-created_at", "-pk"):
        archived = item.owner_archived if role == "lend" else item.renter_archived
        group = item.status if not archived and item.status in groups else "archive"
        groups[group].append(item)
    return groups


@transaction.atomic
def apply(user, key):
    listing = available_listings(user).filter(pk=int(key.split(":")[0])).first()
    request = get_rental_request(user)
    if not listing or match(listing, request).key != key:
        raise ResponseError("Объявление изменилось. Откройте его заново.")
    if (
        not request
        or request.status != "active"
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
            initiator="renter",
        )
    except IntegrityError as error:
        raise ResponseError("Повторный отклик на эту публикацию недоступен.") from error
    return scoped(user, "rent").get(pk=item.pk)


def change(user, role, pk, action):
    expire_pending(pk=pk, pk__in=scoped(user, role).values("pk"))
    with transaction.atomic():
        query = scoped(user, role).filter(pk=pk)
        item = query.select_for_update().first()
        if not item:
            raise ResponseError("Отклик недоступен.")
        if action in ("archive", "restore") and item.status == "accepted":
            field = "owner_archived" if role == "lend" else "renter_archived"
            query.update(**{field: action == "archive"})
        else:
            target = {
                ("lend", "accept"): "accepted",
                ("lend", "reject"): "rejected",
                ("rent", "cancel"): "cancelled",
            }.get((role, action))
            if (
                not target
                or item.status != "pending"
                or item.publication != item.listing.publication
            ):
                raise ResponseError("Действие недоступно.")
            if target == "accepted" and (
                item.listing.status != "active"
                or item.rental_request.status != "active"
            ):
                raise ResponseError("Для принятия обе публикации должны быть активны.")
            if not query.filter(status="pending").update(
                status=target, updated_at=timezone.now()
            ):
                raise ResponseError("Статус уже изменился.")
        return query.get()
