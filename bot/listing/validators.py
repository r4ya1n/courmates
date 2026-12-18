from rentals.exceptions import InvalidBatteryCount
from rentals.services.validation import validate_battery_count


def parse_battery_count(text: str | None) -> int:
    value = (text or "").strip().lstrip("0")
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        raise InvalidBatteryCount("Expected a positive integer")
    return validate_battery_count(int(value))
