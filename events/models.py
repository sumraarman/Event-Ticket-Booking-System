"""Database model and constraints for events."""

from django.db import models
from django.utils import timezone


class Event(models.Model):
    """Represents a ticketed event with a unique code and seat inventory."""

    event_code = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    venue = models.CharField(max_length=255, db_index=True)
    category = models.CharField(max_length=100, db_index=True)
    event_datetime = models.DateTimeField(db_index=True)
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2)
    available_seats = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["event_datetime", "id"]
        indexes = [
            models.Index(fields=["event_datetime", "category"], name="evt_dt_cat_idx"),
            models.Index(fields=["ticket_price"], name="evt_price_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ticket_price__gte=0),
                name="event_ticket_price_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(available_seats__gte=0),
                name="event_available_seats_gte_0",
            ),
        ]

    @property
    def has_started(self) -> bool:
        """Return True if the event start date/time has passed."""
        return self.event_datetime <= timezone.now()

    @property
    def is_sold_out(self) -> bool:
        """Return True when zero seats remain."""
        return self.available_seats == 0

    def __str__(self) -> str:
        return f"{self.event_code} - {self.name}"
