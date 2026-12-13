"""Business logic services for event management with transactional seat locking."""

from django.db import IntegrityError, transaction
from rest_framework.exceptions import NotFound, ValidationError

from .models import Event


def create_event(validated_data: dict) -> Event:
    """Persist a new Event, converting uniqueness collisions into clear 400 errors."""
    try:
        return Event.objects.create(**validated_data)
    except IntegrityError as exc:
        raise ValidationError({"event_code": ["An event with this code already exists."]}) from exc


def update_event(event: Event, validated_data: dict) -> Event:
    """Update an existing Event cleanly with duplicate-code protection."""
    for field, value in validated_data.items():
        setattr(event, field, value)
    try:
        event.save()
    except IntegrityError as exc:
        raise ValidationError({"event_code": ["An event with this code already exists."]}) from exc
    return event


def add_seats_to_event(*, event_id: int, seats: int) -> Event:
    """Atomically add seats to an event using a PostgreSQL row lock."""
    with transaction.atomic():
        try:
            event = Event.objects.select_for_update().get(pk=event_id)
        except Event.DoesNotExist as exc:
            raise NotFound("Event not found.") from exc
        event.available_seats += seats
        event.save(update_fields=["available_seats", "updated_at"])
        return event
