MAX_DESCRIPTION_LENGTH = 500


def parse_price(text: str | None) -> int | None:
    value = (text or "").strip()

    if not value.isascii() or not value.isdecimal():
        return None

    value = value.lstrip("0")

    if not value or len(value) > 10:
        return None

    price = int(value)

    return price if price <= 2_147_483_647 else None
