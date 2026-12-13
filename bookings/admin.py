"""Admin registration for Booking model."""

from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "event",
        "ticket_count",
        "ticket_price_at_booking",
        "total_price",
        "status",
        "booked_at",
    )
    list_filter = ("status",)
    search_fields = ("user__email", "event__event_code", "event__name")
