"""Shared custom DRF serializer fields and mixins."""

from datetime import UTC

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers


class EventDateTimeDisplayMixin:
    """Inject separate ISO `date` and `time` UTC fields alongside `event_datetime`."""

    def to_representation(self, instance) -> dict:
        rep = super().to_representation(instance)
        utc_dt = timezone.localtime(instance.event_datetime, UTC)
        rep["date"] = utc_dt.date().isoformat()
        rep["time"] = utc_dt.strftime("%H:%M:%S")
        return rep


@extend_schema_field(OpenApiTypes.INT)
class StrictIntegerField(serializers.Field):
    """Integer field that strictly rejects booleans, floats, and non-numeric values."""

    default_error_messages = {
        "invalid": "A valid whole number is required.",
        "min_value": "Ensure this value is at least {min_value}.",
    }

    def __init__(self, *, min_value: int | None = None, **kwargs):
        self.min_value = min_value
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, int):
            self.fail("invalid")
        if self.min_value is not None and data < self.min_value:
            self.fail("min_value", min_value=self.min_value)
        return data

    def to_representation(self, value):
        return int(value)
