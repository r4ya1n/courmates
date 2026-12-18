from django.db import models


class Equipment(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Название",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Доступно для выбора",
    )

    sort_order = models.PositiveIntegerField(
        default=0,
        verbose_name="Порядок",
    )

    class Meta:
        ordering = ("sort_order", "name")
        verbose_name = "Предмет комплектации"
        verbose_name_plural = "Комплектация"

    def __str__(self) -> str:
        return self.name
