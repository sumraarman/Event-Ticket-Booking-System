"""Database model and constraints for ticket bookings."""

from django.conf import settings
from django.db import models

from apps.events.models import Event


class Booking(models.Model):
    """Represents a user's ticket reservation for an event with price snapshot."""

    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings",
        db_index=True,
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="bookings",
        db_index=True,
    )
    ticket_count = models.PositiveIntegerField()
    ticket_price_at_booking = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    booked_at = models.DateTimeField(auto_now_add=True, db_index=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CONFIRMED,
        db_index=True,
    )

    class Meta:
        ordering = ["-booked_at", "-id"]
        indexes = [
            models.Index(fields=["user", "-booked_at"], name="bkg_user_booked_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ticket_count__gte=1),
                name="booking_ticket_count_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(ticket_price_at_booking__gte=0),
                name="booking_unit_price_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0),
                name="booking_total_price_gte_0",
            ),
        ]

    @property
    def can_cancel(self) -> bool:
        """Return True if the booking is still confirmed and the event has not started."""
        return self.status == self.Status.CONFIRMED and not self.event.has_started

    def __str__(self) -> str:
        return f"Booking #{self.id} ({self.user.email} -> {self.event.event_code})"
