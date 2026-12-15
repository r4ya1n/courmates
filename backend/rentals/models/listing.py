from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from rentals.choices import PublicationStatus


class Listing(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="listings",
        verbose_name="Владелец",
    )

    microdistrict = models.ForeignKey(
        "locations.Microdistrict",
        on_delete=models.PROTECT,
        related_name="listings",
        verbose_name="Микрорайон",
    )

    bike_model = models.CharField(
        max_length=100,
        verbose_name="Модель велосипеда",
    )

    price_per_day = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="Стоимость за день",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Описание",
    )

    photo_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Фотографии",
    )

    status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.DRAFT,
        verbose_name="Статус",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Дата изменения",
    )

    class Meta:
        verbose_name = "Объявление"
        verbose_name_plural = "Объявления"
        ordering = ("-created_at",)

        constraints = (
            models.UniqueConstraint(
                fields=["owner"],
                condition=models.Q(status=PublicationStatus.ACTIVE),
                name="unique_active_listing_per_owner",
            ),
        )

    def __str__(self):
        return f"{self.bike_model} — {self.price_per_day} ₽/день"

class ListingDate(models.Model):
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="available_dates",
        verbose_name="Объявление",
    )

    date = models.DateField(
        db_index=True,
        verbose_name="Доступная дата",
    )

    class Meta:
        verbose_name = "Доступная дата"
        verbose_name_plural = "Доступные даты"
        ordering = ("date",)

        constraints = (
            models.UniqueConstraint(
                fields=["listing", "date"],
                name="unique_listing_date",
            ),
        )

    def __str__(self):
        return self.date.strftime("%d.%m.%Y")