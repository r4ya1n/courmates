from datetime import date

from django.utils import timezone
from locations.models import Microdistrict

from rentals import exceptions


def validate_microdistrict(microdistrict: Microdistrict) -> None:
    if not isinstance(microdistrict, Microdistrict) or not Microdistrict.objects.filter(
        pk=microdistrict.pk,
        is_active=True,
        district__is_active=True,
        district__city__is_active=True,
    ).exists():
        raise exceptions.MicrodistrictUnavailable("Selected microdistrict is unavailable")


def validate_price(price: int) -> None:
    if type(price) is not int or price <= 0:
        raise exceptions.NonPositivePrice("Price must be a positive integer")


def validate_dates(dates: list[date]) -> list[date]:
    if not dates:
        raise exceptions.MissingDates("Please select at least one date")

    if not isinstance(dates, list) or any(type(day) is not date for day in dates):
        raise exceptions.InvalidDates("Expected a list of dates")

    today = timezone.localdate()
    if any(day < today for day in dates):
        raise exceptions.PastDates("Cannot select past dates")

    return sorted(set(dates))
