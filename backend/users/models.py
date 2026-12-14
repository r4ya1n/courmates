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

    def __str__(self):
        return self.username