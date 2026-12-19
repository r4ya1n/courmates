from typing import TYPE_CHECKING

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from rentals.choices import ListingStatus

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager


class Listing(models.Model):
    publication = models.PositiveIntegerField(default=1, editable=False)
    published_at = models.DateTimeField(null=True, editable=False)
    if TYPE_CHECKING:
        available_dates: RelatedManager[ListingDate]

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

    battery_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="Количество аккумуляторов",
    )

    battery_capacity = models.CharField(
        max_length=100,
        verbose_name="Ёмкость аккумуляторов",
    )

    equipment = models.ManyToManyField(
        "rentals.Equipment",
        related_name="listings",
        blank=True,
        verbose_name="Комплектация",
    )

    custom_equipment = models.TextField(
        blank=True,
        verbose_name="Дополнительная комплектация",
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
        choices=ListingStatus.choices,
        default=ListingStatus.ACTIVE,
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
                name="unique_listing_per_owner",
            ),
            models.CheckConstraint(
                condition=models.Q(price_per_day__gt=0),
                name="listing_positive_price",
            ),
            models.CheckConstraint(
                condition=models.Q(battery_count__gt=0),
                name="listing_positive_battery_count",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=ListingStatus.values),
                name="listing_valid_status",
            ),
            models.CheckConstraint(
                condition=~models.Q(battery_capacity=""),
                name="listing_nonempty_battery_capacity",
            ),
        )

    def __str__(self) -> str:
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

    def __str__(self) -> str:
        return self.date.strftime("%d.%m.%Y")
