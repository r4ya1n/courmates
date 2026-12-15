from django.db import models


class PublicationStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    ACTIVE = "active", "Активно"
    PAUSED = "paused", "Приостановлено"
    CLOSED = "closed", "Закрыто"


class ResponseStatus(models.TextChoices):
    PENDING = "pending", "Ожидает ответа"
    ACCEPTED = "accepted", "Принят"
    REJECTED = "rejected", "Отклонён"
    CANCELLED = "cancelled", "Отозван"
    
class ResponseInitiator(models.TextChoices):
    OWNER = "owner", "Арендодатель"
    RENTER = "renter", "Арендатор"