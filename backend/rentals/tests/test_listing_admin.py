from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from locations.models import City, District, Microdistrict
from users.models import User

from rentals.choices import ListingStatus
from rentals.models import Equipment, Listing, ListingDate


class ListingAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username="admin", is_staff=True, is_superuser=True)
        cls.owner = User.objects.create_user(username="owner")
        district = District.objects.create(city=City.objects.create(name="Пермь"), name="Центр")
        cls.area = Microdistrict.objects.create(
            district=district, name="Садовый", latitude=58, longitude=56
        )

    def test_create_listing_and_display_counts(self):
        self.client.force_login(self.admin)
        today = timezone.localdate()
        url = reverse("admin:rentals_listing_add")
        data = {
            "owner": self.owner.pk,
            "microdistrict": self.area.pk,
            "bike_model": "V8",
            "battery_count": 2,
            "battery_capacity": "2 по 30 А·ч",
            "price_per_day": 500,
            "status": ListingStatus.ACTIVE,
            "photo_ids": '["cover", "second"]',
            "available_dates-TOTAL_FORMS": 1,
            "available_dates-INITIAL_FORMS": 0,
            "available_dates-0-date": today.isoformat(),
        }

        lock = Equipment.objects.create(name="Замок")
        data["equipment"] = [lock.pk]
        self.assertEqual(self.client.post(url, data).status_code, 302)
        listing = Listing.objects.get()
        self.assertEqual(list(listing.equipment.all()), [lock])
        self.assertEqual(listing.photo_ids, ["cover", "second"])
        self.assertEqual(ListingDate.objects.get().date, today)
        page = self.client.get(reverse("admin:rentals_listing_changelist"))
        self.assertContains(page, 'class="field-photo_count">2<')
        self.assertContains(page, 'class="field-battery_count">2<')
