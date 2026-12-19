from typing import TYPE_CHECKING

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from rentals.choices import RentalRequestStatus

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager


class RentalRequest(models.Model):
    if TYPE_CHECKING:
        author_id: int
        required_dates: RelatedManager[RentalRequestDate]

    author = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rental_request",
        verbose_name="Автор",
    )

    microdistrict = models.ForeignKey(
        "locations.Microdistrict",
        on_delete=models.PROTECT,
        related_name="rental_requests",
        verbose_name="Микрорайон",
    )

    preferred_price = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="Желаемая стоимость за день",
    )

    max_price = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="Максимальная стоимость за день",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Пожелания",
    )

    status = models.CharField(
        max_length=20,
        choices=RentalRequestStatus.choices,
        default=RentalRequestStatus.ACTIVE,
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
        verbose_name = "Заявка на аренду"
        verbose_name_plural = "Заявки на аренду"
        ordering = ("-created_at",)

        constraints = (
            models.CheckConstraint(
                condition=models.Q(preferred_price__gt=0), name="request_positive_price"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    preferred_price__lte=models.F("max_price"),
                ),
                name="preferred_price_lte_max_price",
            ),
        )

    def __str__(self) -> str:
        return f"{self.author} — до {self.max_price} ₽/день"


class RentalRequestDate(models.Model):
    rental_request = models.ForeignKey(
        RentalRequest,
        on_delete=models.CASCADE,
        related_name="required_dates",
        verbose_name="Заявка на аренду",
    )

    date = models.DateField(
        db_index=True,
        verbose_name="Желаемая дата",
    )

    class Meta:
        verbose_name = "Желаемая дата"
        verbose_name_plural = "Желаемые даты"
        ordering = ("date",)

        constraints = (
            models.UniqueConstraint(
                fields=["rental_request", "date"],
                name="unique_rental_request_date",
            ),
        )

    def __str__(self) -> str:
        return self.date.strftime("%d.%m.%Y")
