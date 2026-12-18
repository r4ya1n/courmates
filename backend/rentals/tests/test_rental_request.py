from datetime import timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from locations.models import City, District, Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import ListingStatus, RentalRequestStatus, ResponseInitiator
from rentals.models import Listing, RentalRequest, RentalRequestDate, Response
from rentals.services.rental_request import (
    activate_rental_request,
    create_rental_request,
    get_rental_request,
    pause_rental_request,
    update_rental_request,
)


class RentalRequestServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="renter")
        cls.other = User.objects.create_user(username="other")
        cls.city = City.objects.create(name="Пермь")
        cls.district = District.objects.create(city=cls.city, name="Дзержинский")
        cls.area = Microdistrict.objects.create(
            district=cls.district, name="Парковый", latitude=58, longitude=56
        )
        cls.second_area = Microdistrict.objects.create(
            district=cls.district, name="Центр", latitude=58, longitude=56
        )

    def setUp(self):
        self.today = timezone.localdate()
        self.tomorrow = self.today + timedelta(days=1)
        self.data = {
            "user": self.user,
            "microdistrict": self.area,
            "preferred_price": 500,
            "max_price": 700,
            "dates": [self.tomorrow],
            "description": "Для работы",
        }

    def get_existing_request(self) -> RentalRequest:
        request = get_rental_request(self.user)
        if request is None:
            self.fail("Заявка не найдена")
        return request

    def assert_dates(self, request, expected):
        dates = request.required_dates.order_by("date").values_list("date", flat=True)
        self.assertEqual(list(dates), expected)

    def test_user_without_request(self):
        self.assertIsNone(get_rental_request(self.user))

    def test_create_active_request(self):
        created = create_rental_request(**self.data)
        saved = self.get_existing_request()

        self.assertEqual(saved.pk, created.pk)
        self.assertEqual(saved.author_id, self.user.pk)
        self.assertEqual(saved.status, RentalRequestStatus.ACTIVE)
        self.assertEqual(saved.microdistrict, self.area)
        self.assertEqual(saved.preferred_price, 500)
        self.assertEqual(saved.max_price, 700)
        self.assertEqual(saved.description, "Для работы")
        self.assert_dates(saved, [self.tomorrow])

    def test_today_duplicates_and_equal_prices(self):
        self.data.update(
            dates=[self.tomorrow, self.today, self.today],
            max_price=500,
            description="  Курьер  ",
        )
        request = create_rental_request(**self.data)
        self.assert_dates(request, [self.today, self.tomorrow])
        self.assertEqual(request.description, "Курьер")

    def test_invalid_budget(self):
        for preferred, maximum, error in [
            (0, 700, exceptions.NonPositivePrice),
            (-1, 700, exceptions.NonPositivePrice),
            (500, 0, exceptions.NonPositivePrice),
            (True, 700, exceptions.NonPositivePrice),
            (500, 700.5, exceptions.NonPositivePrice),
            (701, 700, exceptions.InvalidPriceRange),
        ]:
            with self.subTest(preferred=preferred, maximum=maximum):
                self.data.update(preferred_price=preferred, max_price=maximum)
                with self.assertRaises(error):
                    create_rental_request(**self.data)
                self.assertFalse(RentalRequest.objects.exists())

    def test_invalid_schedule(self):
        yesterday = self.today - timedelta(days=1)
        for dates, error in [
            ([], exceptions.MissingDates),
            ([yesterday, self.tomorrow], exceptions.PastDates),
            ([self.today.isoformat()], exceptions.InvalidDates),
            ([timezone.now()], exceptions.InvalidDates),
        ]:
            with self.subTest(dates=dates):
                self.data["dates"] = dates
                with self.assertRaises(error):
                    create_rental_request(**self.data)
                self.assertFalse(RentalRequest.objects.exists())

    def test_inactive_location(self):
        for place in [self.city, self.district, self.area]:
            with self.subTest(model=type(place).__name__):
                place.is_active = False
                place.save(update_fields=["is_active"])
                with self.assertRaises(exceptions.MicrodistrictUnavailable):
                    create_rental_request(**self.data)
                place.is_active = True
                place.save(update_fields=["is_active"])

    def test_second_request_rejected_even_on_pause(self):
        original = create_rental_request(**self.data)
        with self.assertRaises(ValueError):
            create_rental_request(**self.data)
        pause_rental_request(user=self.user)
        with self.assertRaises(ValueError):
            create_rental_request(**self.data)
        saved = self.get_existing_request()
        self.assertEqual(saved.pk, original.pk)
        self.assertEqual(saved.status, RentalRequestStatus.PAUSED)

    def test_database_enforces_one_request_per_author(self):
        create_rental_request(**self.data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RentalRequest.objects.create(
                author=self.user,
                microdistrict=self.area,
                preferred_price=500,
                max_price=700,
                status=RentalRequestStatus.PAUSED,
            )

    def test_other_user_cannot_read_or_change_request(self):
        original = create_rental_request(**self.data)
        self.assertIsNone(get_rental_request(self.other))
        self.data.update(user=self.other, description="Чужие изменения")
        with self.assertRaises(ValueError):
            update_rental_request(**self.data)
        with self.assertRaises(ValueError):
            pause_rental_request(user=self.other)
        pause_rental_request(user=self.user)
        with self.assertRaises(ValueError):
            activate_rental_request(user=self.other)
        original.refresh_from_db()
        self.assertEqual(original.description, "Для работы")
        self.assertEqual(original.status, RentalRequestStatus.PAUSED)

    def test_pause_and_resume(self):
        original = create_rental_request(**self.data)
        pause_rental_request(user=self.user)
        paused = self.get_existing_request()
        self.assertEqual(paused.status, RentalRequestStatus.PAUSED)
        self.assertEqual(paused.pk, original.pk)
        activate_rental_request(user=self.user)
        original.refresh_from_db()
        self.assertEqual(original.status, RentalRequestStatus.ACTIVE)
        self.assert_dates(original, [self.tomorrow])

    def test_repeated_status_changes_rejected(self):
        create_rental_request(**self.data)
        with self.assertRaises(ValueError):
            activate_rental_request(user=self.user)
        pause_rental_request(user=self.user)
        with self.assertRaises(ValueError):
            pause_rental_request(user=self.user)

    def test_expired_request_stays_paused(self):
        request = create_rental_request(**self.data)
        pause_rental_request(user=self.user)
        later = self.tomorrow + timedelta(days=1)
        with patch(
            "rentals.services.validation.timezone.localdate", return_value=later
        ), self.assertRaises(exceptions.PastDates):
            activate_rental_request(user=self.user)
        request.refresh_from_db()
        self.assertEqual(request.status, RentalRequestStatus.PAUSED)

    def test_resume_rechecks_location(self):
        request = create_rental_request(**self.data)
        pause_rental_request(user=self.user)
        self.city.is_active = False
        self.city.save(update_fields=["is_active"])
        with self.assertRaises(ValueError):
            activate_rental_request(user=self.user)
        request.refresh_from_db()
        self.assertEqual(request.status, RentalRequestStatus.PAUSED)

    def test_response_participants(self):
        request = create_rental_request(**self.data)
        listing = Listing(owner=self.other)
        for initiator, sender, recipient in [
            (ResponseInitiator.RENTER, self.user, self.other),
            (ResponseInitiator.OWNER, self.other, self.user),
        ]:
            with self.subTest(initiator=initiator):
                response = Response(
                    listing=listing, rental_request=request, initiator=initiator
                )
                self.assertEqual(response.sender, sender)
                self.assertEqual(response.recipient, recipient)

    def test_refill_preserves_id_pause_and_response(self):
        original = create_rental_request(**self.data)
        listing = Listing.objects.create(
            owner=self.other,
            microdistrict=self.area,
            bike_model="V8",
            battery_count=1,
            battery_capacity="30 А·ч",
            photo_ids=["test_photo"],
            price_per_day=500,
            status=ListingStatus.ACTIVE,
        )
        response = Response.objects.create(
            listing=listing, rental_request=original, initiator=ResponseInitiator.RENTER
        )
        pause_rental_request(user=self.user)
        self.data.update(
            microdistrict=self.second_area,
            preferred_price=600,
            max_price=800,
            dates=[self.today, self.today],
            description="  Новый график  ",
        )
        update_rental_request(**self.data)
        saved = self.get_existing_request()

        self.assertEqual(saved.pk, original.pk)
        self.assertEqual(saved.status, RentalRequestStatus.PAUSED)
        self.assertEqual(saved.microdistrict, self.second_area)
        self.assertEqual(saved.preferred_price, 600)
        self.assertEqual(saved.max_price, 800)
        self.assertEqual(saved.description, "Новый график")
        self.assert_dates(saved, [self.today])
        response.refresh_from_db()
        self.assertEqual(response.rental_request_id, saved.pk)

    def test_create_rolls_back_if_dates_fail(self):
        with patch.object(
            RentalRequestDate.objects, "bulk_create", side_effect=IntegrityError
        ), self.assertRaises(IntegrityError):
            create_rental_request(**self.data)
        self.assertFalse(RentalRequest.objects.exists())
        self.assertFalse(RentalRequestDate.objects.exists())

    def test_update_rolls_back_if_dates_fail(self):
        original = create_rental_request(**self.data)
        self.data.update(max_price=900, dates=[self.today], description="Новый график")
        # Ошибка возникает после изменения полей и удаления предыдущих дат.
        with patch.object(
            RentalRequestDate.objects, "bulk_create", side_effect=IntegrityError
        ), self.assertRaises(IntegrityError):
            update_rental_request(**self.data)
        original.refresh_from_db()
        self.assertEqual(original.max_price, 700)
        self.assertEqual(original.description, "Для работы")
        self.assert_dates(original, [self.tomorrow])
