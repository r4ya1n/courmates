from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from geopy.distance import geodesic

from rentals.models import Listing, ListingEvent, RentalRequest, Response, SearchVisit

from .expiry import expire_pending
from .listing import _listings_with_details
from .rental_request import get_rental_request


def distance_points(km, same=False):
    if same:
        return 40
    for limit, points in ((1, 38), (2, 35), (3, 30), (5, 20), (7, 10), (10, 5)):
        if km <= limit:
            return points
    return 0


def price_points(price, preferred, maximum):
    if price <= preferred:
        return 20
    if price >= maximum:
        return 0
    return 20 * (maximum - price) / (maximum - preferred)


def current_days(rows):
    today = timezone.localdate()
    return {row.date for row in rows.all() if row.date >= today}


@dataclass
class Card:
    listing: Listing
    available: set[date]
    required: set[date]
    km: float | None = None
    same: bool = False
    score: float = 0
    suitable: bool = False
    new: bool = False
    pending: bool = False
    viewed: bool = False

    @property
    def common(self):
        return self.available & self.required

    @property
    def group(self):
        if self.pending:
            return 3
        if self.viewed:
            return 2
        return 0 if self.new else 1

    @property
    def key(self):
        item = self.listing
        return (
            f"{item.pk}:{item.publication}:{int(item.updated_at.timestamp() * 1000000)}"
        )


def match(listing: Listing, request: RentalRequest | None):
    required = (
        current_days(request.required_dates)
        if request and request.status == "active"
        else set()
    )
    card = Card(listing, current_days(listing.available_dates), required)
    if not required:
        return card
    a, b = request.microdistrict, listing.microdistrict
    card.same = a.pk == b.pk
    card.km = geodesic((a.latitude, a.longitude), (b.latitude, b.longitude)).km
    price = listing.price_per_day
    card.score = (
        40 * len(card.common) / len(required)
        + distance_points(card.km, card.same)
        + price_points(price, request.preferred_price, request.max_price)
    )
    card.suitable = price <= request.max_price and 2 * len(card.common) >= len(required)
    return card


def available_listings(user):
    return (
        _listings_with_details()
        .filter(
            status="active",
            available_dates__date__gte=timezone.localdate(),
            microdistrict__is_active=True,
            microdistrict__district__is_active=True,
            microdistrict__district__city__is_active=True,
            microdistrict__district__city__name="Пермь",
        )
        .exclude(owner=user)
        .distinct()
    )


def search(user):
    request = get_rental_request(user)
    last = SearchVisit.objects.filter(user=user, mode="all").first()
    viewed = set(
        ListingEvent.objects.filter(
            user=user, kind="view", publication=F("listing__publication")
        ).values_list("listing_id", flat=True)
    )
    if request and not current_days(request.required_dates):
        expire_pending(rental_request=request)
    pending = set(
        Response.objects.filter(
            rental_request__author=user,
            status="pending",
            publication=F("listing__publication"),
        ).values_list("listing_id", flat=True)
    )
    cards = []
    for listing in available_listings(user):
        card = match(listing, request)
        card.viewed = listing.pk in viewed
        card.pending = listing.pk in pending
        published = listing.published_at or listing.created_at
        card.new = bool(last and published > last.visited_at and not card.viewed)
        cards.append(card)
    cards.sort(
        key=lambda c: (
            c.group,
            -c.score,
            -(c.listing.published_at or c.listing.created_at).timestamp(),
            -c.listing.pk,
        )
    )
    return request, cards


@transaction.atomic
def record_view(user, listing, started_at=None):
    ListingEvent.objects.get_or_create(
        user=user, listing=listing, publication=listing.publication, kind="view"
    )
    if started_at:
        SearchVisit.objects.update_or_create(
            user=user, mode="all", defaults={"visited_at": started_at}
        )
