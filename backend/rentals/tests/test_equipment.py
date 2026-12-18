from django.test import TestCase

from rentals.exceptions import EquipmentUnavailable
from rentals.models import Equipment
from rentals.services.equipment import get_active_equipment, validate_equipment_ids


class EquipmentServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.helmet = Equipment.objects.create(name="Шлем", sort_order=10)
        cls.lock = Equipment.objects.create(name="Замок", sort_order=20)
        cls.raincoat = Equipment.objects.create(name="Дождевик", sort_order=20)
        cls.inactive = Equipment.objects.create(name="Фонарь", is_active=False)

    def test_active_equipment_ordered_by_sort_order_and_name(self):
        with self.assertNumQueries(1):
            self.assertEqual(
                get_active_equipment(), [self.helmet, self.raincoat, self.lock]
            )

    def test_empty_selection(self):
        with self.assertNumQueries(0):
            self.assertEqual(validate_equipment_ids([]), [])

    def test_duplicate_ids(self):
        with self.assertNumQueries(1):
            selected = validate_equipment_ids(
                [self.lock.pk, self.helmet.pk, self.lock.pk]
            )
            self.assertEqual(selected, [self.helmet, self.lock])

    def test_unavailable_item_rejects_entire_selection(self):
        for item_id in (self.inactive.pk, self.inactive.pk + 1):
            with (
                self.subTest(item_id=item_id),
                self.assertRaises(EquipmentUnavailable),
            ):
                validate_equipment_ids([self.lock.pk, item_id])

    def test_invalid_ids(self):
        for item_id in (True, 1.0, "1", 0, -1, 2**63, None, []):
            with (
                self.subTest(item_id=item_id),
                self.assertRaises(EquipmentUnavailable),
            ):
                validate_equipment_ids([item_id])
