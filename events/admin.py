"""Admin registration for Event model."""

from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "event_code",
        "name",
        "venue",
        "category",
        "event_datetime",
        "ticket_price",
        "available_seats",
    )
    search_fields = ("event_code", "name", "venue", "category")
    list_filter = ("category",)
