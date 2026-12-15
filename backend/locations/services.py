from geopy.distance import geodesic

from .models import Microdistrict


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