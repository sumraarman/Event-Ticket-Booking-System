"""TDD test suite for event management, upcoming listing, search filters, and seat additions."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


def _create_user_and_token(client: APIClient, *, email: str, is_admin: bool = False) -> str:
    """Create a user (regular or admin) and return a valid JWT access token."""
    password = "StrongPassword123!"
    user = User.objects.create_user(
        username=email.split("@")[0],
        email=email,
        password=password,
        role=User.Role.ADMIN if is_admin else User.Role.USER,
        is_staff=is_admin,
    )
    resp = client.post(
        "/api/auth/login",
        {"email": user.email, "password": password},
        format="json",
    )
    assert resp.status_code == status.HTTP_200_OK
    return resp.data["access"]


@pytest.mark.django_db
class TestEventPermissions:
    """Verify JWT protection and admin-only enforcement on all event endpoints."""

    def setup_method(self):
        self.client = APIClient()
        self.user_token = _create_user_and_token(
            self.client, email="viewer@example.com", is_admin=False
        )
        self.admin_token = _create_user_and_token(
            self.client, email="eventadmin@example.com", is_admin=True
        )

    def test_unauthenticated_requests_are_rejected_with_401(self):
        assert self.client.get("/api/events").status_code == status.HTTP_401_UNAUTHORIZED
        assert self.client.get("/api/events/search").status_code == status.HTTP_401_UNAUTHORIZED
        assert self.client.post("/api/events", {}, format="json").status_code == 401
        assert self.client.put("/api/events/1", {}, format="json").status_code == 401
        assert self.client.delete("/api/events/1").status_code == 401
        assert (
            self.client.post(
                "/api/events/1/add-seats", {"seats": 10}, format="json"
            ).status_code
            == 401
        )

    def test_regular_user_cannot_create_update_delete_or_add_seats(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")
        future = timezone.now() + timedelta(days=5)
        create_resp = self.client.post(
            "/api/events",
            {
                "event_code": "EVT-PERM-1",
                "name": "Permission Check Event",
                "venue": "Main Hall",
                "category": "conference",
                "date": future.date().isoformat(),
                "time": future.strftime("%H:%M:%S"),
                "ticket_price": "50.00",
                "available_seats": 100,
            },
            format="json",
        )
        assert create_resp.status_code == status.HTTP_201_CREATED
        event_id = create_resp.data["id"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.user_token}")
        assert (
            self.client.post("/api/events", {}, format="json").status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            self.client.put(f"/api/events/{event_id}", {}, format="json").status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            self.client.delete(f"/api/events/{event_id}").status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            self.client.post(
                f"/api/events/{event_id}/add-seats", {"seats": 10}, format="json"
            ).status_code
            == status.HTTP_403_FORBIDDEN
        )


@pytest.mark.django_db
class TestEventCrudAndSeatManagement:
    """Tests for create, list upcoming, update, delete, and add-seats endpoints."""

    def setup_method(self):
        self.client = APIClient()
        self.admin_token = _create_user_and_token(
            self.client, email="admin@example.com", is_admin=True
        )
        self.user_token = _create_user_and_token(
            self.client, email="user@example.com", is_admin=False
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")

    def _sample_payload(self, code: str = "EVT-100", days_offset: int = 10, **overrides):
        dt = timezone.now() + timedelta(days=days_offset)
        payload = {
            "event_code": code,
            "name": "Symphony Under The Stars",
            "venue": "Grand Opera House",
            "category": "concert",
            "date": dt.date().isoformat(),
            "time": "19:30:00",
            "ticket_price": "75.50",
            "available_seats": 120,
        }
        payload.update(overrides)
        return payload

    def test_admin_can_create_event_with_required_fields(self):
        response = self.client.post("/api/events", self._sample_payload(), format="json")

        assert response.status_code == status.HTTP_201_CREATED
        data = response.data
        assert data["id"] is not None
        assert data["event_code"] == "EVT-100"
        assert data["name"] == "Symphony Under The Stars"
        assert data["venue"] == "Grand Opera House"
        assert data["category"] == "concert"
        assert Decimal(str(data["ticket_price"])) == Decimal("75.50")
        assert data["available_seats"] == 120
        assert "date" in data and "time" in data

    def test_duplicate_event_code_on_create_is_rejected(self):
        first = self.client.post(
            "/api/events", self._sample_payload(code="UNIQUE-1"), format="json"
        )
        assert first.status_code == status.HTTP_201_CREATED

        dup = self.client.post("/api/events", self._sample_payload(code="UNIQUE-1"), format="json")
        assert dup.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in dup.data

    def test_invalid_price_or_seats_on_create_is_rejected(self):
        neg_price = self.client.post(
            "/api/events",
            self._sample_payload(code="BAD-1", ticket_price="-5.00"),
            format="json",
        )
        assert neg_price.status_code == status.HTTP_400_BAD_REQUEST

        neg_seats = self.client.post(
            "/api/events",
            self._sample_payload(code="BAD-2", available_seats=-1),
            format="json",
        )
        assert neg_seats.status_code == status.HTTP_400_BAD_REQUEST

    def test_list_events_returns_only_upcoming_events_sorted_soonest_first(self):
        from apps.events.models import Event

        now = timezone.now()
        Event.objects.create(
            event_code="PAST-1",
            name="Past Conference",
            venue="Old Hall",
            category="conference",
            event_datetime=now - timedelta(days=2),
            ticket_price=Decimal("40.00"),
            available_seats=30,
        )
        Event.objects.create(
            event_code="FUT-2",
            name="Later Sports Match",
            venue="City Stadium",
            category="sports",
            event_datetime=now + timedelta(days=15),
            ticket_price=Decimal("90.00"),
            available_seats=500,
        )
        Event.objects.create(
            event_code="FUT-1",
            name="Sooner Theatre Play",
            venue="Royal Theatre",
            category="theatre",
            event_datetime=now + timedelta(days=3),
            ticket_price=Decimal("60.00"),
            available_seats=80,
        )

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.user_token}")
        response = self.client.get("/api/events")

        assert response.status_code == status.HTTP_200_OK
        codes = [item["event_code"] for item in response.data]
        assert codes == ["FUT-1", "FUT-2"]

    def test_admin_can_update_event_and_duplicate_code_on_update_is_rejected(self):
        ev1 = self.client.post(
            "/api/events", self._sample_payload(code="UPD-1"), format="json"
        ).data
        self.client.post("/api/events", self._sample_payload(code="UPD-2"), format="json")

        # Updating same code is allowed
        ok_resp = self.client.put(
            f"/api/events/{ev1['id']}",
            self._sample_payload(code="UPD-1", name="Updated Symphony", ticket_price="88.00"),
            format="json",
        )
        assert ok_resp.status_code == status.HTTP_200_OK
        assert ok_resp.data["name"] == "Updated Symphony"
        assert Decimal(str(ok_resp.data["ticket_price"])) == Decimal("88.00")

        # Changing code to another event's code must fail
        dup_resp = self.client.put(
            f"/api/events/{ev1['id']}",
            self._sample_payload(code="UPD-2"),
            format="json",
        )
        assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in dup_resp.data

    def test_admin_can_delete_event(self):
        ev = self.client.post("/api/events", self._sample_payload(code="DEL-1"), format="json").data
        del_resp = self.client.delete(f"/api/events/{ev['id']}")
        assert del_resp.status_code == status.HTTP_204_NO_CONTENT

        get_resp = self.client.get(f"/api/events/{ev['id']}")
        assert get_resp.status_code == status.HTTP_404_NOT_FOUND

    def test_admin_can_add_seats_and_invalid_seat_counts_are_rejected(self):
        ev = self.client.post(
            "/api/events",
            self._sample_payload(code="SEAT-1", available_seats=25),
            format="json",
        ).data

        add_resp = self.client.post(
            f"/api/events/{ev['id']}/add-seats",
            {"seats": 50},
            format="json",
        )
        assert add_resp.status_code == status.HTTP_200_OK
        assert add_resp.data["available_seats"] == 75

        for bad_payload in [{"seats": 0}, {"seats": -10}, {"seats": 2.5}, {"seats": True}, {}]:
            bad_resp = self.client.post(
                f"/api/events/{ev['id']}/add-seats",
                bad_payload,
                format="json",
            )
            assert bad_resp.status_code == status.HTTP_400_BAD_REQUEST

        detail_resp = self.client.get(f"/api/events/{ev['id']}")
        assert detail_resp.data["available_seats"] == 75


@pytest.mark.django_db
class TestEventSearchAndFiltering:
    """Tests for GET /api/events/search across all required filter dimensions."""

    def setup_method(self):
        self.client = APIClient()
        self.admin_token = _create_user_and_token(
            self.client, email="searchadmin@example.com", is_admin=True
        )
        self.user_token = _create_user_and_token(
            self.client, email="searchuser@example.com", is_admin=False
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")

        now = timezone.now()
        self.d5 = (now + timedelta(days=5)).date()
        self.d10 = (now + timedelta(days=10)).date()
        self.d20 = (now + timedelta(days=20)).date()

        events = [
            {
                "event_code": "SRC-ROCK",
                "name": "Indie Rock Night",
                "venue": "Madison Arena",
                "category": "concert",
                "date": self.d5.isoformat(),
                "time": "20:00:00",
                "ticket_price": "45.00",
                "available_seats": 100,
            },
            {
                "event_code": "SRC-DEV",
                "name": "PyCon Tech Summit",
                "venue": "Convention Center",
                "category": "conference",
                "date": self.d10.isoformat(),
                "time": "09:00:00",
                "ticket_price": "150.00",
                "available_seats": 300,
            },
            {
                "event_code": "SRC-CUP",
                "name": "Champions Cup Final",
                "venue": "National Stadium",
                "category": "sports",
                "date": self.d20.isoformat(),
                "time": "18:00:00",
                "ticket_price": "95.00",
                "available_seats": 500,
            },
        ]
        for payload in events:
            assert self.client.post("/api/events", payload, format="json").status_code == 201

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.user_token}")

    def test_search_by_name_venue_category(self):
        by_name = self.client.get("/api/events/search?name=rock")
        assert by_name.status_code == 200
        assert [e["event_code"] for e in by_name.data] == ["SRC-ROCK"]

        by_venue = self.client.get("/api/events/search?venue=convention")
        assert by_venue.status_code == 200
        assert [e["event_code"] for e in by_venue.data] == ["SRC-DEV"]

        by_category = self.client.get("/api/events/search?category=sports")
        assert by_category.status_code == 200
        assert [e["event_code"] for e in by_category.data] == ["SRC-CUP"]

    def test_search_by_date_range_and_price_range(self):
        by_date = self.client.get(
            f"/api/events/search?start_date={self.d5.isoformat()}&end_date={self.d10.isoformat()}"
        )
        assert by_date.status_code == 200
        assert [e["event_code"] for e in by_date.data] == ["SRC-ROCK", "SRC-DEV"]

        by_price = self.client.get("/api/events/search?min_price=50&max_price=120")
        assert by_price.status_code == 200
        assert [e["event_code"] for e in by_price.data] == ["SRC-CUP"]

    def test_search_rejects_invalid_ranges(self):
        bad_price = self.client.get("/api/events/search?min_price=200&max_price=50")
        assert bad_price.status_code == status.HTTP_400_BAD_REQUEST

        bad_date = self.client.get("/api/events/search?start_date=2027-05-10&end_date=2027-05-01")
        assert bad_date.status_code == status.HTTP_400_BAD_REQUEST
