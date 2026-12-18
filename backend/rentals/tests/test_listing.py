from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from locations.models import City, District, Microdistrict
from users.models import User

from rentals.choices import ListingStatus
from rentals.models import Listing, ListingDate


class ListingConstraintTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        city = City.objects.create(name="Пермь")
        district = District.objects.create(city=city, name="Дзержинский")
        cls.listing = Listing.objects.create(
            owner=User.objects.create_user(username="owner"),
            microdistrict=Microdistrict.objects.create(
                district=district, name="Парковый", latitude=58, longitude=56
            ),
            bike_model="V8",
            battery_count=1,
            battery_capacity="30 А·ч",
            price_per_day=500,
            photo_ids=["test_photo"],
        )

    def test_one_listing_per_owner_even_when_paused(self):
        self.assertEqual(self.listing.status, ListingStatus.ACTIVE)
        self.listing.status = ListingStatus.PAUSED
        self.listing.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Listing.objects.create(
                owner=self.listing.owner,
                microdistrict=self.listing.microdistrict,
                bike_model="V9",
                price_per_day=600,
                status=ListingStatus.PAUSED,
            )

    def test_unique_listing_date(self):
        today = timezone.localdate()
        ListingDate.objects.create(listing=self.listing, date=today)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ListingDate.objects.create(listing=self.listing, date=today)

    def test_invalid_listing_fields(self):
        for changes in (
            {"price_per_day": 0},
            {"battery_count": 0},
            {"battery_count": None},
            {"battery_capacity": ""},
            {"status": "draft"},
            {"status": "closed"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Listing.objects.filter(pk=self.listing.pk).update(**changes)

    def test_paused_listing_can_lack_battery_details(self):
        Listing.objects.filter(pk=self.listing.pk).update(
            status=ListingStatus.PAUSED, battery_count=None, battery_capacity=""
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Listing.objects.filter(pk=self.listing.pk).update(status=ListingStatus.ACTIVE)
