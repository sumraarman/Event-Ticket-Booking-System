"""Serializers for booking creation and user booking history display."""

from rest_framework import serializers

from apps.events.models import Event
from config.fields import EventDateTimeDisplayMixin, StrictIntegerField

from .models import Booking


class BookTicketsSerializer(serializers.Serializer):
    """Validate ticket quantity input (must be a whole number >= 1)."""

    tickets = StrictIntegerField(min_value=1)


class BookingEventSummarySerializer(EventDateTimeDisplayMixin, serializers.ModelSerializer):
    """Compact event representation nested inside booking responses."""

    has_started = serializers.BooleanField(read_only=True)

    class Meta:
        model = Event
        fields = (
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "event_datetime",
            "has_started",
        )


class BookingSerializer(serializers.ModelSerializer):
    """Serialize booking details including frozen unit price and cancellation eligibility."""

    event = BookingEventSummarySerializer(read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "user",
            "user_email",
            "event",
            "ticket_count",
            "ticket_price_at_booking",
            "total_price",
            "booked_at",
            "cancelled_at",
            "status",
            "can_cancel",
        )
        read_only_fields = fields
