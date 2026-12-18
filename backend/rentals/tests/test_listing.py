from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from locations.models import City, District, Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import ListingStatus, ResponseInitiator, ResponseStatus
from rentals.models import Listing, ListingDate, RentalRequest, Response
from rentals.services.validation import (
    validate_battery_capacity,
    validate_battery_count,
    validate_bike_model,
    validate_photo_ids,
)


class ListingValidationTests(SimpleTestCase):
    def test_bike_model(self):
        self.assertEqual(validate_bike_model("  Minako V8 "), "Minako V8")
        self.assertEqual(validate_bike_model(" " + "x" * 100), "x" * 100)
        for value in (None, 42, "", "   ", "x" * 101):
            with self.subTest(value=value), self.assertRaises(exceptions.InvalidBikeModel):
                validate_bike_model(value)

    def test_battery_count(self):
        self.assertEqual(validate_battery_count(1), 1)
        for value in (None, True, 0, -1, 1.5, "2", 2**63):
            with (
                self.subTest(value=value),
                self.assertRaises(exceptions.InvalidBatteryCount),
            ):
                validate_battery_count(value)

    def test_battery_capacity(self):
        for text in ("60 А·ч", "2 по 30 А·ч", "30 + 45 А·ч", "x" * 100):
            self.assertEqual(validate_battery_capacity(f"  {text}  "), text)
        for value in (None, 60, "", "   ", "x" * 101):
            with (
                self.subTest(value=value),
                self.assertRaises(exceptions.InvalidBatteryCapacity),
            ):
                validate_battery_capacity(value)

    def test_photo_order_and_count_boundaries(self):
        self.assertEqual(validate_photo_ids([" cover "]), ["cover"])
        photos = ["cover", "c", "a", "b", "d"]
        self.assertEqual(validate_photo_ids(photos), photos)

    def test_invalid_photos(self):
        for value in (
            None, "file", {"id": "file"}, ("file",), [], ["file"] * 6,
            [""], ["cover", "   "], [1], [None], [["file"]],
        ):
            with self.subTest(value=value), self.assertRaises(exceptions.InvalidPhotoIds):
                validate_photo_ids(value)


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
                battery_count=1,
                battery_capacity="30 А·ч",
                photo_ids=["test_photo"],
                price_per_day=600,
                status=ListingStatus.PAUSED,
            )

    def test_unique_listing_date(self):
        today = timezone.localdate()
        ListingDate.objects.create(listing=self.listing, date=today)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ListingDate.objects.create(listing=self.listing, date=today)

    def test_blocking_responses_prevent_duplicates(self):
        request = RentalRequest.objects.create(
            author=User.objects.create_user(username="renter"),
            microdistrict=self.listing.microdistrict,
            preferred_price=400,
            max_price=600,
        )
        responses = Response.objects.filter(listing=self.listing, rental_request=request)
        for initiator in ResponseInitiator:
            Response.objects.create(
                listing=self.listing,
                rental_request=request,
                initiator=initiator,
                status=ResponseStatus.ARCHIVED,
            )

        current = Response.objects.create(
            listing=self.listing,
            rental_request=request,
            initiator=ResponseInitiator.RENTER,
        )
        self.assertEqual(responses.count(), 3)
        Response.objects.create(listing=self.listing, rental_request=request,
                                initiator=ResponseInitiator.RENTER, status=ResponseStatus.CANCELLED)
        for status in (
            ResponseStatus.PENDING,
            ResponseStatus.ACCEPTED,
            ResponseStatus.REJECTED,
        ):
            with self.subTest(status=status):
                current.status = status
                current.save(update_fields=["status"])
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Response.objects.create(
                        listing=self.listing,
                        rental_request=request,
                        initiator=ResponseInitiator.OWNER,
                    )

    def test_invalid_listing_fields(self):
        for changes in (
            {"price_per_day": 0},
            {"battery_count": 0},
            {"battery_count": None},
            {"battery_capacity": ""},
            {"status": "draft"},
            {"status": "closed"},
        ):
            with (
                self.subTest(changes=changes),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                Listing.objects.filter(pk=self.listing.pk).update(**changes)

    def test_paused_listing_requires_battery_details(self):
        for changes in ({"battery_count": None}, {"battery_capacity": ""}):
            with (
                self.subTest(changes=changes),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                Listing.objects.filter(pk=self.listing.pk).update(
                    status=ListingStatus.PAUSED, **changes
                )
