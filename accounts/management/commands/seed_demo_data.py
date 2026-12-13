"""Idempotent management command to seed demo admin/user accounts and sample events."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.events.models import Event

User = get_user_model()


class Command(BaseCommand):
    """Populate PostgreSQL with starter demo accounts and upcoming events."""

    help = "Seed an admin user, regular user, and sample upcoming events idempotently."

    def handle(self, *args, **options):
        admin_user, created_admin = User.objects.get_or_create(
            email="admin@eventpass.dev",
            defaults={
                "username": "eventpass_admin",
                "first_name": "Admin",
                "last_name": "Manager",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created_admin:
            admin_user.set_password("AdminPass123!")
            admin_user.save()

        regular_user, created_user = User.objects.get_or_create(
            email="alex@eventpass.dev",
            defaults={
                "username": "alex_attendee",
                "first_name": "Alex",
                "last_name": "Rivera",
                "role": User.Role.USER,
            },
        )
        if created_user:
            regular_user.set_password("UserPass123!")
            regular_user.save()

        now = timezone.now().replace(minute=0, second=0, microsecond=0)
        sample_events = [
            {
                "event_code": "CONC-2026-01",
                "name": "Midnight Synthwave Live",
                "venue": "Skyline Arena, Bengaluru",
                "category": "concert",
                "event_datetime": now + timedelta(days=5, hours=19),
                "ticket_price": Decimal("49.00"),
                "available_seats": 140,
            },
            {
                "event_code": "CONF-2026-02",
                "name": "Global AI & Cloud Summit",
                "venue": "Grand Convention Hall, Mumbai",
                "category": "conference",
                "event_datetime": now + timedelta(days=12, hours=9),
                "ticket_price": Decimal("129.00"),
                "available_seats": 85,
            },
            {
                "event_code": "SPRT-2026-03",
                "name": "Premier T20 Night Clash",
                "venue": "National Cricket Stadium, Pune",
                "category": "sports",
                "event_datetime": now + timedelta(days=18, hours=18),
                "ticket_price": Decimal("65.00"),
                "available_seats": 220,
            },
            {
                "event_code": "THTR-2026-04",
                "name": "The Clockwork Illusion",
                "venue": "Royal Opera Theatre, Delhi",
                "category": "theatre",
                "event_datetime": now + timedelta(days=25, hours=20),
                "ticket_price": Decimal("55.00"),
                "available_seats": 0,
            },
        ]

        created_count = 0
        for item in sample_events:
            _, created = Event.objects.get_or_create(
                event_code=item["event_code"],
                defaults=item,
            )
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete (created {created_count} new events; "
                f"admin=admin@eventpass.dev, user=alex@eventpass.dev)."
            )
        )
