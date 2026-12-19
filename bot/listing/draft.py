from datetime import date, datetime

from django.utils import timezone
from locations.models import Microdistrict
from rentals import exceptions
from rentals.models import Listing
from rentals.services.listing import (
    ListingForm,
    create_listing,
    recreate_listing,
    update_listing,
)
from users.models import User


def edit_draft(listing: Listing) -> dict[str, object]:
    area = listing.microdistrict
    equipment = list(listing.equipment.all())
    today = timezone.localdate()
    original = {
        "microdistrict_id": area.pk,
        "bike_model": listing.bike_model,
        "battery_count": listing.battery_count,
        "battery_capacity": listing.battery_capacity,
        "equipment_ids": sorted(item.pk for item in equipment),
        "custom_equipment": listing.custom_equipment,
        "photo_ids": listing.photo_ids,
        "price_per_day": listing.price_per_day,
        "dates": sorted(
            item.date.isoformat()
            for item in listing.available_dates.all()
            if item.date >= today
        ),
        "description": listing.description,
    }
    return dict(
        **original,
        original=original,
        district_id=area.district_id,
        district_name=area.district.name,
        microdistrict_name=area.name,
        equipment_names=[item.name for item in equipment],
    )


def _area(data: dict) -> Microdistrict:
    area = Microdistrict.objects.filter(
        pk=data["microdistrict_id"], district_id=data["district_id"]
    ).first()
    if area is None:
        raise exceptions.MicrodistrictUnavailable
    return area


def save_draft(user: User, data: dict) -> Listing | None:
    if data["mode"] == "edit":
        changes = {
            key: data[key] for key, old in data["original"].items() if data[key] != old
        }
        if not changes:
            return None
        if "microdistrict_id" in changes:
            changes.pop("microdistrict_id")
            changes["microdistrict"] = _area(data)
        if "dates" in changes:
            changes["dates"] = [date.fromisoformat(day) for day in changes["dates"]]
        return update_listing(
            user=user,
            listing_id=data["listing_id"],
            expected_updated_at=datetime.fromisoformat(data["expected_updated_at"]),
            **changes,
        )

    form: ListingForm = {
        "microdistrict": _area(data),
        "bike_model": data["bike_model"],
        "battery_count": data["battery_count"],
        "battery_capacity": data["battery_capacity"],
        "equipment_ids": data["equipment_ids"],
        "custom_equipment": data.get("custom_equipment", ""),
        "photo_ids": data["photo_ids"],
        "price_per_day": data["price_per_day"],
        "dates": [date.fromisoformat(day) for day in data["dates"]],
        "description": data.get("description", ""),
    }
    if data["mode"] == "refill":
        return recreate_listing(
            user=user,
            listing_id=data["listing_id"],
            expected_updated_at=datetime.fromisoformat(data["expected_updated_at"]),
            **form,
        )
    return create_listing(user=user, **form)
