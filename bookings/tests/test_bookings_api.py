"""TDD test suite for ticket bookings, cancellation rules, and concurrency safety."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.events.models import Event

User = get_user_model()


def _create_user_and_token(email: str, *, is_admin: bool = False) -> tuple[User, str]:
    password = "StrongPassword123!"
    user = User.objects.create_user(
        username=email.split("@")[0],
        email=email,
        password=password,
        role=User.Role.ADMIN if is_admin else User.Role.USER,
        is_staff=is_admin,
    )
    client = APIClient()
    resp = client.post(
        "/api/auth/login",
        {"email": user.email, "password": password},
        format="json",
    )
    assert resp.status_code == status.HTTP_200_OK
    return user, resp.data["access"]


def _create_event(
    *,
    code: str = "EVT-BOOK-1",
    hours_offset: int = 48,
    price: str = "50.00",
    seats: int = 10,
) -> Event:
    return Event.objects.create(
        event_code=code,
        name=f"Event {code}",
        venue="Central Arena",
        category="concert",
        event_datetime=timezone.now() + timedelta(hours=hours_offset),
        ticket_price=Decimal(price),
        available_seats=seats,
    )


@pytest.mark.django_db
class TestTicketBookingRules:
    """Tests for POST /api/events/:id/book and GET /api/bookings/me."""

    def setup_method(self):
        self.client = APIClient()
        self.user_a, self.token_a = _create_user_and_token("alice.book@example.com")
        self.user_b, self.token_b = _create_user_and_token("bob.book@example.com")
        self.admin, self.admin_token = _create_user_and_token(
            "admin.book@example.com", is_admin=True
        )
        self.event = _create_event(code="BOOK-100", price="75.00", seats=10)

    def test_booking_and_my_bookings_require_authentication(self):
        assert (
            self.client.post(
                f"/api/events/{self.event.id}/book", {"tickets": 1}, format="json"
            ).status_code
            == status.HTTP_401_UNAUTHORIZED
        )
        assert self.client.get("/api/bookings/me").status_code == status.HTTP_401_UNAUTHORIZED

    def test_book_valid_tickets_reduces_seats_and_snapshots_price(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_a}")
        response = self.client.post(
            f"/api/events/{self.event.id}/book",
            {"tickets": 3},
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.data
        assert data["ticket_count"] == 3
        assert Decimal(str(data["ticket_price_at_booking"])) == Decimal("75.00")
        assert Decimal(str(data["total_price"])) == Decimal("225.00")
        assert data["status"] == "confirmed"
        assert data["booked_at"] is not None
        assert data["event"]["id"] == self.event.id

        self.event.refresh_from_db()
        assert self.event.available_seats == 7

        # Changing event price later must NOT alter existing booking's price snapshot
        self.event.ticket_price = Decimal("120.00")
        self.event.save(update_fields=["ticket_price"])

        me_resp = self.client.get("/api/bookings/me")
        assert me_resp.status_code == status.HTTP_200_OK
        assert len(me_resp.data) == 1
        assert Decimal(str(me_resp.data[0]["ticket_price_at_booking"])) == Decimal("75.00")
        assert Decimal(str(me_resp.data[0]["total_price"])) == Decimal("225.00")

    def test_invalid_ticket_counts_are_rejected_without_changing_seats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_a}")
        for bad_payload in [
            {"tickets": 0},
            {"tickets": -2},
            {"tickets": 1.5},
            {"tickets": True},
            {"tickets": "two"},
            {},
        ]:
            resp = self.client.post(
                f"/api/events/{self.event.id}/book",
                bad_payload,
                format="json",
            )
            assert resp.status_code == status.HTTP_400_BAD_REQUEST

        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_booking_more_than_available_seats_is_rejected_without_changing_seats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_a}")
        resp = self.client.post(
            f"/api/events/{self.event.id}/book",
            {"tickets": 11},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in resp.data

        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_booking_past_event_is_rejected(self):
        past_event = _create_event(code="PAST-BOOK", hours_offset=-3, seats=20)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_a}")
        resp = self.client.post(
            f"/api/events/{past_event.id}/book",
            {"tickets": 2},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        past_event.refresh_from_db()
        assert past_event.available_seats == 20

    def test_my_bookings_returns_only_logged_in_users_bookings(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_a}")
        self.client.post(f"/api/events/{self.event.id}/book", {"tickets": 2}, format="json")

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_b}")
        self.client.post(f"/api/events/{self.event.id}/book", {"tickets": 1}, format="json")

        bob_bookings = self.client.get("/api/bookings/me")
        assert bob_bookings.status_code == status.HTTP_200_OK
        assert len(bob_bookings.data) == 1
        assert bob_bookings.data[0]["ticket_count"] == 1


@pytest.mark.django_db
class TestBookingCancellationRules:
    """Tests for POST /api/bookings/:id/cancel."""

    def setup_method(self):
        self.client = APIClient()
        self.owner, self.owner_token = _create_user_and_token("owner@example.com")
        self.other_user, self.other_token = _create_user_and_token("other@example.com")
        self.admin, self.admin_token = _create_user_and_token(
            "admin.cancel@example.com", is_admin=True
        )
        self.event = _create_event(code="CANCEL-1", seats=10)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
        book_resp = self.client.post(
            f"/api/events/{self.event.id}/book",
            {"tickets": 4},
            format="json",
        )
        assert book_resp.status_code == status.HTTP_201_CREATED
        self.booking_id = book_resp.data["id"]

    def test_owner_can_cancel_before_event_starts_and_restores_seats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
        resp = self.client.post(f"/api/bookings/{self.booking_id}/cancel")

        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["status"] == "cancelled"
        assert resp.data["cancelled_at"] is not None

        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_non_owner_including_admin_cannot_cancel_another_users_booking(self):
        for non_owner_token in [self.other_token, self.admin_token]:
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {non_owner_token}")
            resp = self.client.post(f"/api/bookings/{self.booking_id}/cancel")
            assert resp.status_code == status.HTTP_403_FORBIDDEN

        self.event.refresh_from_db()
        assert self.event.available_seats == 6

    def test_duplicate_cancellation_is_rejected_and_does_not_restore_seats_twice(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
        first = self.client.post(f"/api/bookings/{self.booking_id}/cancel")
        assert first.status_code == status.HTTP_200_OK

        second = self.client.post(f"/api/bookings/{self.booking_id}/cancel")
        assert second.status_code == status.HTTP_400_BAD_REQUEST

        self.event.refresh_from_db()
        assert self.event.available_seats == 10

    def test_cancellation_after_event_starts_is_rejected(self):
        self.event.event_datetime = timezone.now() - timedelta(minutes=5)
        self.event.save(update_fields=["event_datetime"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
        resp = self.client.post(f"/api/bookings/{self.booking_id}/cancel")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

        self.event.refresh_from_db()
        assert self.event.available_seats == 6


@pytest.mark.django_db(transaction=True)
class TestConcurrentBookings:
    """Verify PostgreSQL row locking prevents overselling under concurrent requests."""

    def test_concurrent_bookings_cannot_oversell_available_seats(self):
        event = _create_event(code="RACE-1", price="30.00", seats=5)
        tokens = [
            _create_user_and_token(f"racer{i}@example.com")[1]
            for i in range(5)
        ]

        barrier = threading.Barrier(5)

        def attempt_booking(token: str) -> int:
            try:
                client = APIClient()
                client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
                barrier.wait(timeout=10)
                resp = client.post(
                    f"/api/events/{event.id}/book",
                    {"tickets": 2},
                    format="json",
                )
                return resp.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(pool.map(attempt_booking, tokens))

        assert statuses.count(status.HTTP_201_CREATED) == 2
        assert statuses.count(status.HTTP_400_BAD_REQUEST) == 3

        event.refresh_from_db()
        assert event.available_seats == 1
