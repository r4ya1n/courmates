from typing import TYPE_CHECKING

from django.db import models

from rentals.choices import ResponseInitiator, ResponseStatus

if TYPE_CHECKING:
    from users.models import User

from .listing import Listing
from .rental_request import RentalRequest


class Response(models.Model):
    publication = models.PositiveIntegerField(default=1, editable=False)
    owner_archived = models.BooleanField(default=False)
    renter_archived = models.BooleanField(default=False)
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="responses",
        verbose_name="Объявление",
    )

    rental_request = models.ForeignKey(
        RentalRequest,
        on_delete=models.CASCADE,
        related_name="responses",
        verbose_name="Заявка на аренду",
    )

    initiator = models.CharField(
        max_length=10,
        choices=ResponseInitiator.choices,
        verbose_name="Инициатор",
    )

    message = models.TextField(
        blank=True,
        verbose_name="Сообщение",
    )

    status = models.CharField(
        max_length=20,
        choices=ResponseStatus.choices,
        default=ResponseStatus.PENDING,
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
        verbose_name = "Отклик"
        verbose_name_plural = "Отклики"
        ordering = ("-created_at",)

        constraints = (
            models.UniqueConstraint(
                fields=["listing", "rental_request", "publication"],
                condition=models.Q(
                    status__in=[
                        ResponseStatus.PENDING,
                        ResponseStatus.ACCEPTED,
                        ResponseStatus.REJECTED,
                    ]
                ),
                name="unique_blocking_response_per_publication",
            ),
        )

    @property
    def sender(self) -> User:
        if self.initiator == ResponseInitiator.OWNER:
            return self.listing.owner

        return self.rental_request.author

    @property
    def recipient(self) -> User:
        if self.initiator == ResponseInitiator.OWNER:
            return self.rental_request.author

        return self.listing.owner

    if TYPE_CHECKING:
        rental_request_id: int

        def get_status_display(self) -> str: ...

    def __str__(self) -> str:
        return f"Отклик #{self.pk} — {self.get_status_display()}"
