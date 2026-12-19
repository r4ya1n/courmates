from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    telegram_id = models.BigIntegerField(
        unique=True,
        null=True,
        blank=True,
    )
    telegram_username = models.CharField(
        max_length=64,
        blank=True,
    )

    phone = models.CharField("Телефон", max_length=32, blank=True)
    notify_matches = models.BooleanField("Новые велосипеды", default=True)

    def __str__(self) -> str:
        return self.username
