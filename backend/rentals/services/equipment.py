from rentals import exceptions
from rentals.models import Equipment


def get_active_equipment() -> list[Equipment]:
    return list(Equipment.objects.filter(is_active=True))


def validate_equipment_ids(equipment_ids: list[int]) -> list[Equipment]:
    if not isinstance(equipment_ids, list) or any(
        type(item_id) is not int or not 0 < item_id < 2**63
        for item_id in equipment_ids
    ):
        raise exceptions.EquipmentUnavailable("Invalid equipment IDs")

    unique_ids = set(equipment_ids)
    if not unique_ids:
        return []

    equipment = list(Equipment.objects.filter(is_active=True, pk__in=unique_ids))
    if len(equipment) != len(unique_ids):
        raise exceptions.EquipmentUnavailable("Selected equipment is unavailable")

    return equipment
