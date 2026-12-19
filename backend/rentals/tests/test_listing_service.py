from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from locations.models import City, District, Microdistrict
from users.models import User

from rentals import exceptions
from rentals.choices import ListingStatus, ResponseInitiator, ResponseStatus
from rentals.models import Equipment, Listing, ListingDate, Response
from rentals.services.listing import (
    activate_listing,
    create_listing,
    get_listing,
    pause_listing,
    recreate_listing,
    update_listing,
    update_listing_dates,
)
from rentals.services.rental_request import create_rental_request


class ListingTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="owner")
        cls.other = User.objects.create_user(username="other")
        cls.city = City.objects.create(name="Пермь")
        cls.district = District.objects.create(city=cls.city, name="Дзержинский")
        cls.area = Microdistrict.objects.create(
            district=cls.district, name="Парковый", latitude=58, longitude=56
        )
        cls.lock = Equipment.objects.create(name="Замок")
        cls.helmet = Equipment.objects.create(name="Шлем")

    def setUp(self):
        self.today = timezone.localdate()
        self.tomorrow = self.today + timedelta(days=1)
        self.data = {
            "user": self.user,
            "microdistrict": self.area,
            "bike_model": "  Minako V8 ",
            "battery_count": 2,
            "battery_capacity": " 30 + 45 А·ч ",
            "photo_ids": ["cover", "second"],
            "price_per_day": 500,
            "dates": [self.tomorrow, self.today, self.today],
        }


class ListingServiceTests(ListingTestCase):
    def test_create_and_read_listing_without_lazy_queries(self):
        created = create_listing(
            **self.data,
            equipment_ids=[self.helmet.pk, self.lock.pk, self.lock.pk],
            custom_equipment=" Насос ",
            description=" Залог по договорённости ",
        )
        self.assertIsNone(get_listing(self.other))
        self.assertEqual(Equipment.objects.count(), 2)
        with self.assertNumQueries(3):
            saved = get_listing(self.user)
        if saved is None:
            self.fail("Объявление не найдено")
        self.assertEqual(saved.pk, created.pk)
        with self.assertNumQueries(0):
            for listing in (created, saved):
                self.assertEqual(listing.owner, self.user)
                self.assertEqual(listing.microdistrict, self.area)
                self.assertEqual(listing.microdistrict.district.city, self.city)
                self.assertEqual(listing.status, ListingStatus.ACTIVE)
                self.assertEqual(listing.bike_model, "Minako V8")
                self.assertEqual(listing.battery_count, 2)
                self.assertEqual(listing.battery_capacity, "30 + 45 А·ч")
                self.assertEqual(listing.price_per_day, 500)
                self.assertEqual(listing.photo_ids, ["cover", "second"])
                self.assertEqual(listing.custom_equipment, "Насос")
                self.assertEqual(listing.description, "Залог по договорённости")
                self.assertEqual(list(listing.equipment.all()), [self.lock, self.helmet])
                self.assertEqual(
                    [item.date for item in listing.available_dates.all()],
                    [self.today, self.tomorrow],
                )

    def test_create_without_optional_fields_alongside_rental_request(self):
        create_rental_request(
            user=self.user, microdistrict=self.area, preferred_price=400,
            max_price=500, dates=[self.today],
        )
        self.assertIsNone(get_listing(self.user))
        listing = create_listing(**self.data)
        self.assertEqual(list(listing.equipment.all()), [])
        self.assertEqual(listing.custom_equipment, "")
        self.assertEqual(listing.description, "")

    def test_second_listing_rejected_even_on_pause(self):
        listing = create_listing(**self.data, equipment_ids=[self.lock.pk])
        with self.assertRaises(exceptions.ListingAlreadyExists):
            create_listing(**self.data)
        listing.status = ListingStatus.PAUSED
        listing.save(update_fields=["status"])
        self.lock.is_active = False
        self.lock.save(update_fields=["is_active"])
        with self.assertRaises(exceptions.ListingAlreadyExists):
            create_listing(**self.data)
        saved = get_listing(self.user)
        if saved is None:
            self.fail("Приостановленное объявление не найдено")
        self.assertEqual(saved.pk, listing.pk)
        self.assertEqual(saved.status, ListingStatus.PAUSED)
        self.assertEqual(list(saved.equipment.all()), [self.lock])

    def test_publication_requires_complete_form_without_extra_fields(self):
        incomplete = self.data.copy()
        del incomplete["dates"]
        for form in (incomplete, {**self.data, "status": ListingStatus.PAUSED}):
            with self.subTest(fields=form.keys()), self.assertRaises(exceptions.ListingError):
                create_listing(**form)
        self.assertFalse(Listing.objects.exists())

    def test_invalid_publication(self):
        self.lock.is_active = False
        self.lock.save(update_fields=["is_active"])
        for field, value, error in [
            ("bike_model", " ", exceptions.InvalidBikeModel),
            ("battery_count", 0, exceptions.InvalidBatteryCount),
            ("battery_capacity", "", exceptions.InvalidBatteryCapacity),
            ("price_per_day", 0, exceptions.NonPositivePrice),
            ("price_per_day", -1, exceptions.NonPositivePrice),
            ("photo_ids", [], exceptions.InvalidPhotoIds),
            ("dates", [], exceptions.MissingDates),
            ("dates", [self.today - timedelta(days=1)], exceptions.PastDates),
            ("equipment_ids", [self.lock.pk], exceptions.EquipmentUnavailable),
            ("equipment_ids", [self.helmet.pk + 1], exceptions.EquipmentUnavailable),
            ("description", None, exceptions.ListingError),
            ("custom_equipment", 1, exceptions.ListingError),
        ]:
            with self.subTest(field=field, value=value):
                with self.assertRaises(error):
                    create_listing(**{**self.data, field: value})
                self.assertFalse(Listing.objects.exists())

    def test_inactive_location(self):
        for place in (self.city, self.district, self.area):
            with self.subTest(model=type(place).__name__):
                place.is_active = False
                place.save(update_fields=["is_active"])
                with self.assertRaises(exceptions.MicrodistrictUnavailable):
                    create_listing(**self.data)
                place.is_active = True
                place.save(update_fields=["is_active"])

    def test_creation_rolls_back_if_dates_fail(self):
        with (
            patch.object(ListingDate.objects, "bulk_create", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            create_listing(**self.data, equipment_ids=[self.lock.pk])
        self.assertFalse(Listing.objects.exists())
        self.assertFalse(ListingDate.objects.exists())
        self.assertFalse(Listing.equipment.through.objects.exists())


class ListingUpdateTests(ListingTestCase):
    def setUp(self):
        super().setUp()
        self.data.update(
            bike_model="V8",
            battery_count=1,
            battery_capacity="30 А·ч",
            photo_ids=["cover"],
            equipment_ids=[self.lock.pk],
            dates=[self.today],
            custom_equipment="Насос",
            description="Залог",
        )
        self.listing = create_listing(**self.data)
        self.edit = {
            "user": self.user,
            "listing_id": self.listing.pk,
            "expected_updated_at": self.listing.updated_at,
        }

    def test_partial_update_preserves_expired_dates_equipment_and_response(self):
        request = create_rental_request(
            user=self.other, microdistrict=self.area, preferred_price=400,
            max_price=500, dates=[self.today],
        )
        response = Response.objects.create(
            listing=self.listing, rental_request=request, initiator=ResponseInitiator.RENTER
        )
        yesterday = self.today - timedelta(days=1)
        ListingDate.objects.filter(listing=self.listing).update(date=yesterday)
        self.lock.is_active = False
        self.lock.save(update_fields=["is_active"])
        updated = update_listing(**self.edit, description="  Без залога ")
        self.assertEqual(updated.description, "Без залога")
        self.assertEqual(updated.pk, self.listing.pk)
        self.assertEqual(updated.owner, self.user)
        self.assertEqual(updated.created_at, self.listing.created_at)
        self.assertGreater(updated.updated_at, self.listing.updated_at)
        self.assertEqual(updated.status, ListingStatus.ACTIVE)
        self.assertEqual(updated.price_per_day, 500)
        self.assertEqual(updated.photo_ids, ["cover"])
        self.assertEqual(list(updated.equipment.all()), [self.lock])
        self.assertEqual([d.date for d in updated.available_dates.all()], [yesterday])
        response.refresh_from_db()
        self.assertEqual(response.listing, updated)
        self.assertEqual(response.status, ResponseStatus.PENDING)

    def test_replace_fields_and_clear_optional_values(self):
        area = Microdistrict.objects.create(
            district=self.area.district, name="Центр", latitude=58, longitude=56
        )
        updated = update_listing(
            **self.edit, microdistrict=area, bike_model=" V9 ", battery_count=2,
            battery_capacity=" 2 по 30 А·ч ", price_per_day=600,
            photo_ids=["second", "first"], equipment_ids=[self.helmet.pk],
            custom_equipment=" Камера ", dates=[self.tomorrow],
        )
        self.assertEqual(updated.microdistrict, area)
        self.assertEqual(updated.bike_model, "V9")
        self.assertEqual(updated.battery_count, 2)
        self.assertEqual(updated.battery_capacity, "2 по 30 А·ч")
        self.assertEqual(updated.price_per_day, 600)
        self.assertEqual(updated.photo_ids, ["second", "first"])
        self.assertEqual(list(updated.equipment.all()), [self.helmet])
        self.assertEqual(updated.custom_equipment, "Камера")
        self.assertEqual([d.date for d in updated.available_dates.all()], [self.tomorrow])
        self.edit["expected_updated_at"] = updated.updated_at
        cleared = update_listing(
            **self.edit, equipment_ids=[], custom_equipment="", description=""
        )
        self.assertEqual(list(cleared.equipment.all()), [])
        self.assertEqual(cleared.description, "")
        self.assertEqual(cleared.custom_equipment, "")

    def test_schedule_update_on_pause_invalidates_previous_version(self):
        Listing.objects.filter(pk=self.listing.pk).update(status=ListingStatus.PAUSED)
        updated = update_listing_dates(**self.edit, dates=[self.tomorrow, self.tomorrow])
        self.assertEqual(updated.status, ListingStatus.PAUSED)
        self.assertEqual(updated.bike_model, self.listing.bike_model)
        self.assertEqual([d.date for d in updated.available_dates.all()], [self.tomorrow])
        with self.assertRaises(exceptions.StaleListing):
            update_listing(**self.edit, price_per_day=100)
        with self.assertRaises(exceptions.StaleListing):
            update_listing_dates(**self.edit, dates=[self.today])
        updated.refresh_from_db()
        self.assertEqual(updated.price_per_day, 500)
        self.assertEqual([d.date for d in updated.available_dates.all()], [self.tomorrow])

    def test_cannot_change_owner_or_edit_another_users_listing(self):
        with self.assertRaises(exceptions.ListingNotFound):
            update_listing(
                user=self.other,
                listing_id=self.listing.pk,
                expected_updated_at=self.listing.updated_at,
                description="Чужое",
            )
        for field, value in (
            ("owner", self.other),
            ("owner_id", self.other.pk),
            ("status", ListingStatus.PAUSED),
            ("created_at", self.listing.created_at - timedelta(days=1)),
        ):
            payload = self.edit.copy()
            payload[field] = value
            with self.subTest(field=field), self.assertRaises(exceptions.ListingError):
                update_listing(**payload)
        self.assertEqual(Listing.objects.get().owner, self.user)

    def test_empty_update_and_protected_fields_leave_version_intact(self):
        for changes in ({}, {"publication": 2}, {"status": ListingStatus.PAUSED}):
            with self.subTest(changes=changes), self.assertRaises(exceptions.ListingError):
                update_listing(**self.edit, **changes)
        self.assertEqual(Listing.objects.get().updated_at, self.listing.updated_at)

    def test_invalid_price_is_reported_before_invalid_description(self):
        with self.assertRaises(exceptions.NonPositivePrice):
            update_listing(**self.edit, price_per_day=0, description=None)
        self.assertEqual(Listing.objects.get().updated_at, self.listing.updated_at)

    def test_invalid_changes_leave_version_intact(self):
        for changes, error in [
            ({"dates": []}, exceptions.MissingDates),
            ({"dates": [self.today - timedelta(days=1)]}, exceptions.PastDates),
            ({"photo_ids": []}, exceptions.InvalidPhotoIds),
            ({"equipment_ids": [-1]}, exceptions.EquipmentUnavailable),
            ({"price_per_day": 0}, exceptions.NonPositivePrice),
        ]:
            with self.subTest(changes=changes), self.assertRaises(error):
                update_listing(**self.edit, **changes)
        self.assertEqual(Listing.objects.get().updated_at, self.listing.updated_at)

    def test_date_failure_rolls_back_all_changes(self):
        with (
            patch.object(ListingDate.objects, "bulk_create", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            update_listing(
                **self.edit,
                equipment_ids=[self.helmet.pk],
                price_per_day=900,
                dates=[self.tomorrow],
            )
        saved = Listing.objects.get()
        self.assertEqual(saved.updated_at, self.listing.updated_at)
        self.assertEqual(saved.price_per_day, 500)
        self.assertEqual(list(saved.equipment.all()), [self.lock])
        self.assertEqual([d.date for d in saved.available_dates.all()], [self.today])


class ListingStatusTests(ListingTestCase):
    def setUp(self):
        super().setUp()
        self.listing = create_listing(**self.data, equipment_ids=[self.lock.pk])

    def test_pause_and_activate_preserve_details_and_responses(self):
        for author, status in (
            (self.other, ResponseStatus.PENDING),
            (User.objects.create_user(username="renter"), ResponseStatus.ACCEPTED),
        ):
            request = create_rental_request(
                user=author,
                microdistrict=self.area,
                preferred_price=400,
                max_price=500,
                dates=[self.today],
            )
            Response.objects.create(
                listing=self.listing,
                rental_request=request,
                initiator=ResponseInitiator.RENTER,
                status=status,
            )
        responses = Response.objects.order_by("pk").values()
        original = list(responses)
        self.lock.is_active = False
        self.lock.save(update_fields=["is_active"])
        previous = self.listing
        for change, expected in (
            (pause_listing, ListingStatus.PAUSED),
            (activate_listing, ListingStatus.ACTIVE),
        ):
            changed = change(user=self.user)
            self.assertEqual(changed.pk, self.listing.pk)
            self.assertEqual(changed.status, expected)
            self.assertGreater(changed.updated_at, previous.updated_at)
            self.assertEqual(changed.created_at, self.listing.created_at)
            self.assertEqual(changed.photo_ids, self.listing.photo_ids)
            self.assertEqual(list(responses.all()), original)
            with self.assertNumQueries(0):
                self.assertEqual(list(changed.equipment.all()), [self.lock])
                self.assertEqual(
                    [day.date for day in changed.available_dates.all()],
                    [self.today, self.tomorrow],
                )
            previous = changed

    def test_repeated_transitions(self):
        with self.assertRaises(exceptions.ListingAlreadyActive):
            activate_listing(user=self.user)
        paused = pause_listing(user=self.user)
        with self.assertRaises(exceptions.ListingAlreadyPaused):
            pause_listing(user=self.user)
        self.assertEqual(Listing.objects.get().updated_at, paused.updated_at)

    def test_user_without_listing(self):
        for change in (pause_listing, activate_listing):
            with self.assertRaises(exceptions.ListingNotFound):
                change(user=self.other)
        self.assertEqual(Listing.objects.get().updated_at, self.listing.updated_at)

    def test_expired_schedule_requires_new_dates(self):
        later = self.tomorrow + timedelta(days=1)
        with patch("rentals.services.listing.timezone.localdate", return_value=later):
            self.assertEqual(Listing.objects.get().status, ListingStatus.ACTIVE)
            paused = pause_listing(user=self.user)
            with self.assertRaises(exceptions.MissingDates):
                activate_listing(user=self.user)
            saved = Listing.objects.get()
            self.assertEqual(saved.status, ListingStatus.PAUSED)
            self.assertEqual(saved.updated_at, paused.updated_at)
            update_listing_dates(
                user=self.user, listing_id=paused.pk,
                expected_updated_at=paused.updated_at, dates=[later],
            )
            self.assertEqual(activate_listing(user=self.user).status, ListingStatus.ACTIVE)

    def test_past_dates_are_preserved_if_today_is_available(self):
        pause_listing(user=self.user)
        with patch("rentals.services.listing.timezone.localdate", return_value=self.tomorrow):
            active = activate_listing(user=self.user)
        self.assertEqual(active.status, ListingStatus.ACTIVE)
        self.assertEqual(
            [day.date for day in active.available_dates.all()], [self.today, self.tomorrow]
        )

    def test_activation_rechecks_location(self):
        pause_listing(user=self.user)
        for place in (self.city, self.district, self.area):
            with self.subTest(place=type(place).__name__):
                place.is_active = False
                place.save(update_fields=["is_active"])
                with self.assertRaises(exceptions.MicrodistrictUnavailable):
                    activate_listing(user=self.user)
                self.assertEqual(Listing.objects.get().status, ListingStatus.PAUSED)
                place.is_active = True
                place.save(update_fields=["is_active"])


class ListingRecreationTests(ListingTestCase):
    def setUp(self):
        super().setUp()
        self.original = create_listing(
            **self.data,
            equipment_ids=[self.lock.pk],
            description="Залог",
            custom_equipment="Насос",
        )
        self.new_area = Microdistrict.objects.create(
            district=self.district, name="Центр", latitude=58, longitude=56
        )
        self.form = {
            "user": self.user,
            "listing_id": self.original.pk,
            "expected_updated_at": self.original.updated_at,
            "microdistrict": self.new_area,
            "bike_model": " V9 ",
            "battery_count": 1,
            "battery_capacity": " 60 А·ч ",
            "photo_ids": ["new", "back"],
            "price_per_day": 750,
            "dates": [self.tomorrow],
        }

    def make_response(self, status: ResponseStatus, initiator: ResponseInitiator) -> Response:
        author = User.objects.create_user(username=f"{status}_{initiator}")
        request = create_rental_request(
            user=author,
            microdistrict=self.area,
            preferred_price=400,
            max_price=500,
            dates=[self.today],
        )
        return Response.objects.create(
            listing=self.original, rental_request=request, initiator=initiator, status=status
        )

    def test_replace_all_fields_in_place(self):
        saved = recreate_listing(
            **self.form,
            equipment_ids=[self.helmet.pk],
            custom_equipment=" Камера ",
            description=" Без залога ",
        )
        self.assertEqual(Listing.objects.count(), 1)
        self.assertEqual(saved.pk, self.original.pk)
        self.assertEqual(saved.owner, self.user)
        self.assertEqual(saved.created_at, self.original.created_at)
        self.assertGreater(saved.updated_at, self.original.updated_at)
        self.assertEqual(saved.status, ListingStatus.ACTIVE)
        self.assertEqual(saved.microdistrict, self.new_area)
        self.assertEqual(saved.bike_model, "V9")
        self.assertEqual(saved.battery_count, 1)
        self.assertEqual(saved.battery_capacity, "60 А·ч")
        self.assertEqual(saved.photo_ids, ["new", "back"])
        self.assertEqual(saved.price_per_day, 750)
        self.assertEqual(saved.custom_equipment, "Камера")
        self.assertEqual(saved.description, "Без залога")
        with self.assertNumQueries(0):
            self.assertEqual(list(saved.equipment.all()), [self.helmet])
            self.assertEqual([d.date for d in saved.available_dates.all()], [self.tomorrow])

    def test_republish_paused_listing_clears_omitted_fields(self):
        paused = pause_listing(user=self.user)
        self.form["expected_updated_at"] = paused.updated_at
        saved = recreate_listing(**self.form)
        self.assertEqual(saved.pk, paused.pk)
        self.assertEqual(saved.status, ListingStatus.ACTIVE)
        self.assertEqual(list(saved.equipment.all()), [])
        self.assertEqual(saved.custom_equipment, "")
        self.assertEqual(saved.description, "")

    def test_only_pending_responses_are_archived_in_both_directions(self):
        pending = [
            self.make_response(ResponseStatus.PENDING, initiator)
            for initiator in ResponseInitiator
        ]
        for status in ResponseStatus:
            if status != ResponseStatus.PENDING:
                self.make_response(status, ResponseInitiator.RENTER)
        unchanged = Response.objects.exclude(pk__in=[r.pk for r in pending]).order_by("pk")
        before = list(unchanged.values())
        saved = recreate_listing(**self.form)
        self.assertEqual(list(unchanged.values()), before)
        for response in pending:
            response.refresh_from_db()
            self.assertEqual(response.status, ResponseStatus.EXPIRED)
            Response.objects.create(
                listing=saved,
                rental_request=response.rental_request,
                initiator=response.initiator,
            )

    def test_repeated_confirmation_preserves_new_response(self):
        saved = recreate_listing(**self.form)
        response = self.make_response(ResponseStatus.PENDING, ResponseInitiator.OWNER)
        with self.assertRaises(exceptions.StaleListing):
            recreate_listing(**self.form)
        response.refresh_from_db()
        self.assertEqual(response.status, ResponseStatus.PENDING)
        self.assertEqual(Listing.objects.get().updated_at, saved.updated_at)

    def test_wrong_owner_and_invalid_form(self):
        response = self.make_response(ResponseStatus.PENDING, ResponseInitiator.RENTER)
        self.form["user"] = self.other
        with self.assertRaises(exceptions.ListingNotFound):
            recreate_listing(**self.form)
        self.form["user"] = self.user
        self.form["photo_ids"] = []
        with self.assertRaises(exceptions.InvalidPhotoIds):
            recreate_listing(**self.form)
        self.assertEqual(Listing.objects.get().updated_at, self.original.updated_at)
        response.refresh_from_db()
        self.assertEqual(response.status, ResponseStatus.PENDING)

    def test_date_failure_rolls_back_recreation_and_archiving(self):
        self.make_response(ResponseStatus.PENDING, ResponseInitiator.RENTER)
        original = Listing.objects.values().get()
        response = Response.objects.values().get()
        dates = list(ListingDate.objects.values())
        with (
            patch.object(ListingDate.objects, "bulk_create", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            recreate_listing(**self.form, equipment_ids=[self.helmet.pk])
        self.assertEqual(Listing.objects.values().get(), original)
        self.assertEqual(Response.objects.values().get(), response)
        self.assertEqual(list(ListingDate.objects.values()), dates)
        self.assertEqual(list(Listing.objects.get().equipment.all()), [self.lock])
