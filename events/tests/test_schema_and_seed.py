"""Tests for OpenAPI/Swagger documentation and demo data seed command."""

import pytest
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APIClient

from apps.events.models import Event


@pytest.mark.django_db
class TestOpenApiAndSeedCommand:
    """Verify Swagger/OpenAPI endpoints and idempotent seeding."""

    def test_openapi_schema_and_swagger_ui_are_accessible(self):
        client = APIClient()
        schema_resp = client.get("/api/schema/")
        assert schema_resp.status_code == status.HTTP_200_OK

        docs_resp = client.get("/api/docs/")
        assert docs_resp.status_code == status.HTTP_200_OK

    def test_seed_demo_data_command_is_idempotent(self):
        call_command("seed_demo_data")
        first_count = Event.objects.count()
        assert first_count == 4

        call_command("seed_demo_data")
        assert Event.objects.count() == first_count
