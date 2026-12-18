from runpy import run_module

from django.test import TestCase, override_settings
from users.models import User

from rentals.choices import ListingStatus, ResponseStatus
from rentals.models import Equipment, Listing, ListingDate, RentalRequest, Response
from rentals.services.validation import validate_photo_ids


@override_settings(DEBUG=True)
class RentalSeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        run_module("locations.seed")

    @override_settings(DEBUG=False)
    def test_seed_requires_debug(self):
        with self.assertRaises(RuntimeError):
            run_module("rentals.seed")
        self.assertFalse(User.objects.exists())
        self.assertFalse(Equipment.objects.exists())

    def test_repeat_seed_preserves_ids_and_archived_responses(self):
        run_module("rentals.seed")
        items = list(Equipment.objects.values_list("pk", flat=True))
        listings = set(Listing.objects.values_list("pk", flat=True))
        response = Response.objects.get(
            listing__owner__username="seed_user_1",
            status=ResponseStatus.PENDING,
        )
        response.status = ResponseStatus.ARCHIVED
        response.save()
        run_module("rentals.seed")
        self.assertEqual(list(Equipment.objects.values_list("pk", flat=True)), items)
        self.assertEqual(
            list(Equipment.objects.values_list("sort_order", flat=True)),
            list(range(10, 80, 10)),
        )
        self.assertEqual(set(Listing.objects.values_list("pk", flat=True)), listings)
        self.assertEqual(len(listings), 5)
        self.assertEqual(User.objects.count(), 12)
        self.assertEqual(RentalRequest.objects.count(), 7)
        self.assertEqual(ListingDate.objects.count(), 25)
        self.assertEqual(Response.objects.count(), 6)
        response.refresh_from_db()
        self.assertEqual(response.status, ResponseStatus.ARCHIVED)
        self.assertEqual(
            set(Listing.objects.values_list("status", flat=True)), set(ListingStatus)
        )
        for listing in Listing.objects.all():
            self.assertEqual(validate_photo_ids(listing.photo_ids), listing.photo_ids)
            self.assertGreater(listing.battery_count, 0)
            self.assertTrue(listing.battery_capacity)

    def test_admin_equipment_changes_are_preserved(self):
        run_module("rentals.seed")
        lock = Equipment.objects.get(name="Замок")
        lock.sort_order = 99
        lock.is_active = False
        lock.save()
        first = Listing.objects.get(owner__username="seed_user_1")
        last = Listing.objects.get(owner__username="seed_user_5")
        last.equipment.remove(lock)
        run_module("rentals.seed")
        lock.refresh_from_db()
        self.assertFalse(lock.is_active)
        self.assertEqual(lock.sort_order, 99)
        self.assertIn(lock, first.equipment.all())
        self.assertNotIn(lock, last.equipment.all())

    def test_username_collision_rolls_back_seed(self):
        real = User.objects.create_user(username="seed_user_5", first_name="Ирина")
        with self.assertRaises(RuntimeError):
            run_module("rentals.seed")
        self.assertEqual(User.objects.get(), real)
        self.assertFalse(Equipment.objects.exists())
        self.assertFalse(Listing.objects.exists())
