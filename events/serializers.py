"""Serializers for event creation, updates, display, and seat additions."""

from datetime import UTC, datetime
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from config.fields import EventDateTimeDisplayMixin, StrictIntegerField

from .models import Event


class EventSerializer(EventDateTimeDisplayMixin, serializers.ModelSerializer):
    """Serialize Event records with separate date/time fields alongside event_datetime."""

    date = serializers.DateField(write_only=True, required=False)
    time = serializers.TimeField(write_only=True, required=False)
    event_datetime = serializers.DateTimeField(required=False)
    available_seats = StrictIntegerField(min_value=0)
    ticket_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )
    has_started = serializers.BooleanField(read_only=True)
    is_sold_out = serializers.BooleanField(read_only=True)

    class Meta:
        model = Event
        fields = (
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "date",
            "time",
            "event_datetime",
            "ticket_price",
            "available_seats",
            "has_started",
            "is_sold_out",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "has_started", "is_sold_out", "created_at", "updated_at")

    def validate_event_code(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Event code cannot be blank.")
        qs = Event.objects.filter(event_code__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                f"An event with code '{cleaned}' already exists."
            )
        return cleaned

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Event name cannot be blank.")
        return cleaned

    def validate_venue(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Venue cannot be blank.")
        return cleaned

    def validate_category(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise serializers.ValidationError("Category cannot be blank.")
        return cleaned

    def validate(self, attrs: dict) -> dict:
        date_val = attrs.pop("date", None)
        time_val = attrs.pop("time", None)
        event_dt = attrs.get("event_datetime")

        if event_dt is not None:
            if timezone.is_naive(event_dt):
                attrs["event_datetime"] = timezone.make_aware(event_dt, UTC)
        elif date_val is not None or time_val is not None:
            if date_val is None or time_val is None:
                if self.instance is None:
                    raise serializers.ValidationError(
                        "Both 'date' and 'time' are required when 'event_datetime' is omitted."
                    )
                existing = self.instance.event_datetime
                date_val = date_val or existing.date()
                time_val = time_val or existing.time()
            combined = datetime.combine(date_val, time_val)
            attrs["event_datetime"] = timezone.make_aware(combined, UTC)
        elif self.instance is None:
            raise serializers.ValidationError(
                "Provide either 'event_datetime' or both 'date' and 'time'."
            )

        return attrs


class AddSeatsSerializer(serializers.Serializer):
    """Validate seat count additions (must be a whole number >= 1)."""

    seats = StrictIntegerField(min_value=1)
