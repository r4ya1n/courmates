from datetime import timedelta

from rentals.models import ListingDate, Response
from rentals.services.listing import activate_listing, create_listing, pause_listing
from rentals.services.rental_request import create_rental_request
from rentals.services.responses import ResponseError, apply, change, inbox
from rentals.services.search import search

from .test_listing_service import ListingTestCase


class ResponseTests(ListingTestCase):
    def setUp(self):
        super().setUp()
        for user in (self.user, self.other):
            user.phone = "+70000000000"
            user.save()
        self.listing = create_listing(**self.data)
        create_rental_request(
            user=self.other,
            microdistrict=self.area,
            preferred_price=100,
            max_price=200,
            dates=[self.tomorrow + timedelta(days=1)],
        )
        self.key = search(self.other)[1][0].key
        self.item = apply(self.other, self.key)

    def test_retry_after_cancel_only(self):
        with self.assertRaises(ResponseError):
            apply(self.other, self.key)
        change(self.other, "rent", self.item.pk, "cancel")
        second = apply(self.other, self.key)
        self.assertEqual(Response.objects.count(), 2)
        change(self.user, "lend", second.pk, "reject")
        with self.assertRaises(ResponseError):
            apply(self.other, self.key)

    def test_access_pause_and_personal_archive(self):
        pk = self.item.pk
        with self.assertRaises(ResponseError):
            change(self.other, "lend", pk, "accept")
        pause_listing(user=self.user)
        with self.assertRaises(ResponseError):
            change(self.user, "lend", pk, "accept")
        activate_listing(user=self.user)
        change(self.user, "lend", pk, "accept")
        change(self.user, "lend", pk, "archive")
        self.assertEqual(inbox(self.user, "lend")["archive"], [self.item])
        self.assertEqual(inbox(self.other, "rent")["accepted"], [self.item])
        change(self.user, "lend", pk, "restore")
        self.assertEqual(inbox(self.user, "lend")["accepted"], [self.item])

    def test_expired(self):
        ListingDate.objects.all().delete()
        with self.assertRaises(ResponseError):
            change(self.user, "lend", self.item.pk, "accept")
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, "expired")

    def test_recreation_keeps_contacts_and_allows_new_pair(self):
        from rentals.services.listing import recreate_listing

        change(self.user, "lend", self.item.pk, "accept")
        saved = recreate_listing(
            listing_id=self.listing.pk,
            expected_updated_at=self.listing.updated_at,
            **self.data,
        )
        with self.assertRaises(ResponseError):
            apply(self.other, self.key)
        new = apply(self.other, search(self.other)[1][0].key)
        self.assertEqual(new.publication, saved.publication)
        self.assertNotEqual(new.publication, self.item.publication)
        accepted = inbox(self.other, "rent")["accepted"]
        self.assertEqual(accepted[0].listing.owner.phone, self.user.phone)

    def test_price_change_requires_current_card(self):
        from rentals.services.listing import update_listing

        change(self.other, "rent", self.item.pk, "cancel")
        update_listing(
            user=self.user,
            listing_id=self.listing.pk,
            expected_updated_at=self.listing.updated_at,
            price_per_day=900,
        )
        with self.assertRaises(ResponseError):
            apply(self.other, self.key)
        apply(self.other, search(self.other)[1][0].key)
