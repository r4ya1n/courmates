from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class City(models.Model):
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Город"
        verbose_name_plural = "Города"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class District(models.Model):
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="districts",
    )
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Район"
        verbose_name_plural = "Районы"
        ordering = ("name",)
        constraints = (
            models.UniqueConstraint(
                fields=["city", "name"],
                name="unique_district_per_city",
            ),
        )

    def __str__(self) -> str:
        return f"{self.city} — {self.name}"


class Microdistrict(models.Model):
    district = models.ForeignKey(
        District,
        on_delete=models.PROTECT,
        related_name="microdistricts",
    )
    name = models.CharField(max_length=100)

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90),
        ],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180),
        ],
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Микрорайон"
        verbose_name_plural = "Микрорайоны"
        ordering = ("name",)
        constraints = (
            models.UniqueConstraint(
                fields=["district", "name"],
                name="unique_microdistrict_per_district",
            ),
        )

    def __str__(self) -> str:
        return f"{self.district} — {self.name}"
