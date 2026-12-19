from django.conf import settings
from django.db import models


class SearchVisit(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    mode = models.CharField(max_length=16)
    visited_at = models.DateTimeField()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["user", "mode"], name="last_search_visit"),
        )


class ListingEvent(models.Model):
    class Kind(models.TextChoices):
        VIEW = "view", "Просмотр"
        MATCH = "match", "Уведомление о велосипеде"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    listing = models.ForeignKey("rentals.Listing", on_delete=models.CASCADE)
    publication = models.PositiveIntegerField()
    kind = models.CharField(max_length=12, choices=Kind)
    mode = models.CharField(max_length=16, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["user", "listing", "publication", "kind", "mode"],
                name="unique_listing_event",
            ),
        )
