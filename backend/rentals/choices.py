from django.db import models


class RentalRequestStatus(models.TextChoices):
    ACTIVE = "active", "Активна"
    PAUSED = "paused", "Приостановлена"


class ListingStatus(models.TextChoices):
    ACTIVE = "active", "Активно"
    PAUSED = "paused", "Приостановлено"


class ResponseStatus(models.TextChoices):
    PENDING = "pending", "Ожидает ответа"
    ACCEPTED = "accepted", "Принят"
    REJECTED = "rejected", "Отклонён"
    CANCELLED = "cancelled", "Отозван"
    ARCHIVED = "archived", "В архиве"
    EXPIRED = "expired", "Неактуален"


class ResponseInitiator(models.TextChoices):
    OWNER = "owner", "Арендодатель"
    RENTER = "renter", "Арендатор"
