from geopy.distance import geodesic

from .models import District, Microdistrict


def get_active_districts() -> list[District]:
    return list(
        District.objects.filter(
            city__name="Пермь",
            city__is_active=True,
            is_active=True,
            microdistricts__is_active=True,
        )
        .distinct()
        .order_by("name")
    )


def get_active_microdistricts(
    district_id: int,
) -> list[Microdistrict]:

    return list(
        Microdistrict.objects.select_related("district")
        .filter(
            district_id=district_id,
            district__city__name="Пермь",
            district__city__is_active=True,
            district__is_active=True,
            is_active=True,
        )
        .order_by("name")
    )


def calculate_distance(
    first: Microdistrict,
    second: Microdistrict,
) -> float:
    return round(
        geodesic(
            (first.latitude, first.longitude),
            (second.latitude, second.longitude),
        ).km,
        2,
    )
