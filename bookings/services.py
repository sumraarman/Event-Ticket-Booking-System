"""Transactional booking and cancellation services with PostgreSQL row locks."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.events.models import Event

from .models import Booking


def book_tickets(*, user, event_id: int, ticket_count: int) -> Booking:
    """Atomically book tickets for an upcoming event while preventing overselling."""
    with transaction.atomic():
        try:
            event = Event.objects.select_for_update().get(pk=event_id)
        except Event.DoesNotExist as exc:
            raise NotFound("Event not found.") from exc

        if event.has_started:
            raise ValidationError(
                {"event": ["Cannot book tickets for an event that has already started."]}
            )

        if ticket_count > event.available_seats:
            raise ValidationError(
                {
                    "tickets": [
                        f"Only {event.available_seats} seat(s) available for this event."
                    ]
                }
            )

        event.available_seats -= ticket_count
        event.save(update_fields=["available_seats", "updated_at"])

        unit_price = event.ticket_price
        total_price = unit_price * ticket_count

        return Booking.objects.create(
            user=user,
            event=event,
            ticket_count=ticket_count,
            ticket_price_at_booking=unit_price,
            total_price=total_price,
            status=Booking.Status.CONFIRMED,
        )


def cancel_booking(*, user, booking_id: int) -> Booking:
    """Atomically cancel a booking owned by the user before event start and restore seats."""
    with transaction.atomic():
        try:
            booking = Booking.objects.select_for_update().select_related("event").get(
                pk=booking_id
            )
        except Booking.DoesNotExist as exc:
            raise NotFound("Booking not found.") from exc

        if booking.user_id != user.id:
            raise PermissionDenied("Only the user who made this booking can cancel it.")

        # Lock the event row as well so seat restoration stays consistent with concurrent bookings
        event = Event.objects.select_for_update().get(pk=booking.event_id)

        if booking.status == Booking.Status.CANCELLED:
            raise ValidationError({"status": ["This booking has already been cancelled."]})

        if event.has_started:
            raise ValidationError(
                {"event": ["Cannot cancel a booking after the event has started."]}
            )

        booking.status = Booking.Status.CANCELLED
        booking.cancelled_at = timezone.now()
        booking.save(update_fields=["status", "cancelled_at"])

        event.available_seats += booking.ticket_count
        event.save(update_fields=["available_seats", "updated_at"])

        booking.event = event
        return booking
