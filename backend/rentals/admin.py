from django.contrib import admin

from rentals.models import ListingEvent, SearchVisit

from .models import (
    Equipment,
    Listing,
    ListingDate,
    RentalRequest,
    RentalRequestDate,
    Response,
)


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)


class ListingDateInline(admin.TabularInline):
    model = ListingDate
    extra = 1


class RentalRequestDateInline(admin.TabularInline):
    model = RentalRequestDate
    extra = 1
    
@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    filter_horizontal = ("equipment",)

    @admin.display(description="Фотографии")
    def photo_count(self, obj: Listing) -> int:
        return len(obj.photo_ids) if isinstance(obj.photo_ids, list) else 0

    list_display = (
        "id",
        "owner",
        "bike_model",
        "battery_count",
        "photo_count",
        "microdistrict",
        "price_per_day",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "microdistrict__district",
        "created_at",
    )

    search_fields = (
        "owner__telegram_username",
        "owner__telegram_id",
        "bike_model",
        "microdistrict__name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "owner",
        "microdistrict__district__city",
    )

    inlines = (ListingDateInline,)
    
    
@admin.register(RentalRequest)
class RentalRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "author",
        "microdistrict",
        "preferred_price",
        "max_price",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "microdistrict__district",
        "created_at",
    )

    search_fields = (
        "author__telegram_username",
        "author__telegram_id",
        "microdistrict__name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "author",
        "microdistrict__district__city",
    )

    inlines = (RentalRequestDateInline,)
    
@admin.register(Response)
class ResponseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "listing",
        "rental_request",
        "initiator",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "initiator",
        "created_at",
    )

    search_fields = (
        "listing__owner__telegram_username",
        "rental_request__author__telegram_username",
        "listing__bike_model",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "listing__owner",
        "rental_request__author",
    )

admin.site.register([ListingEvent, SearchVisit])
