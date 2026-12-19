from django.utils import timezone

from rentals.models import SearchVisit
from rentals.services.listing import create_listing, pause_listing
from rentals.services.rental_request import create_rental_request
from rentals.services.search import distance_points, price_points, record_view, search

from .test_listing_service import ListingTestCase


class SearchTests(ListingTestCase):
    def test_distance_points(self):
        for km, points in [
            (0, 40),
            (0.5, 38),
            (3, 28),
            (3.01, 27.96),
            (5, 20),
            (7, 12),
            (9.99, 0.04),
            (10, 0),
            (12, 0),
        ]:
            with self.subTest(km=km):
                self.assertAlmostEqual(distance_points(km), points)

    def test_scoring(self):
        self.assertEqual(price_points(500, 500, 500), 20)
        self.assertEqual(price_points(501, 500, 500), 0)
        self.assertEqual(price_points(550, 500, 700), 15)
        self.assertEqual(40 + distance_points(7) + price_points(500, 500, 700), 72)
        self.assertEqual(32 + distance_points(0.5) + price_points(500, 500, 700), 90)

    def test_visibility_and_threshold(self):
        self.data["dates"] = [self.today]
        listing = create_listing(**self.data)
        self.assertFalse(search(self.user)[1])
        self.assertIsNone(search(self.other)[1][0].km)
        create_rental_request(
            user=self.other,
            microdistrict=self.area,
            preferred_price=500,
            max_price=500,
            dates=[self.today, self.tomorrow],
        )
        card = search(self.other)[1][0]
        self.assertTrue(card.suitable)
        self.assertEqual(card.score, 80)
        self.assertFalse(SearchVisit.objects.exists())
        record_view(self.other, listing, timezone.now())
        self.assertEqual(search(self.other)[1][0].group, 2)
        pause_listing(user=self.user)
        self.assertFalse(search(self.other)[1])


class NotificationTests(ListingTestCase):
    def test_only_new_unseen_delivery_for_opted_in_user(self):
        from rentals.models import ListingEvent
        from rentals.services.notifications import recipients

        self.other.telegram_id = 123
        self.other.save()
        create_rental_request(
            user=self.other,
            microdistrict=self.area,
            preferred_price=400,
            max_price=500,
            dates=[self.today],
        )
        listing = create_listing(**self.data)
        self.assertEqual(recipients(listing)[0][0], self.other)
        self.other.notify_matches = False
        self.other.save()
        self.assertFalse(recipients(listing))
        self.other.notify_matches = True
        self.other.save()
        ListingEvent.objects.create(
            user=self.other, listing=listing, publication=1, kind="match"
        )
        self.assertFalse(recipients(listing))
        self.assertFalse(search(self.other)[1][0].viewed)


class HistoryTests(ListingTestCase):
    def test_shared_queue_with_pending_last(self):
        from users.models import User

        from rentals.models import Response

        request = create_rental_request(
            user=self.other,
            microdistrict=self.area,
            preferred_price=400,
            max_price=500,
            dates=[self.today],
        )
        listings = []
        for i in range(4):
            owner = User.objects.create_user(username=f"owner{i}")
            listings.append(create_listing(**{**self.data, "user": owner}))
            if i == 2:
                record_view(self.other, listings[1], timezone.now())
        Response.objects.create(
            listing=listings[2], rental_request=request, initiator="renter"
        )
        cards = search(self.other)[1]
        self.assertEqual([card.group for card in cards], [0, 1, 2, 3])
        self.assertEqual(
            [card.listing for card in cards], [listings[i] for i in (3, 0, 1, 2)]
        )
