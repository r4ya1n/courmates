from django.contrib import admin

from .models import City, District, Microdistrict


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "city", "is_active")
    list_filter = ("city",)


@admin.register(Microdistrict)
class MicrodistrictAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "district",
        "latitude",
        "longitude",
        "is_active",
    )
    list_filter = ("district__city", "district")
    search_fields = ("name",)
