"""TDD test suite for authentication, registration, login, and role permissions."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


@pytest.mark.django_db
class TestUserRegistration:
    """Tests for POST /api/auth/register."""

    def setup_method(self):
        self.client = APIClient()
        self.url = "/api/auth/register"

    def test_register_valid_user_returns_201_and_hashes_password(self):
        payload = {
            "email": "alice@example.com",
            "username": "alice",
            "password": "StrongPassword123!",
            "first_name": "Alice",
            "last_name": "Smith",
        }
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        user = User.objects.get(email="alice@example.com")
        assert user.username == "alice"
        assert user.first_name == "Alice"
        assert user.last_name == "Smith"
        assert user.role == User.Role.USER
        assert user.is_admin is False
        assert user.check_password("StrongPassword123!")
        assert user.password != "StrongPassword123!"
        assert response.data["user"]["email"] == "alice@example.com"
        assert response.data["user"]["role"] == "user"
        assert "password" not in response.data["user"]

    def test_register_without_username_auto_generates_unique_username(self):
        payload = {
            "email": "bob@example.com",
            "password": "StrongPassword123!",
            "name": "Bob Jones",
        }
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        user = User.objects.get(email="bob@example.com")
        assert user.username
        assert user.first_name == "Bob"
        assert user.last_name == "Jones"

    def test_register_ignores_role_escalation_attempts(self):
        payload = {
            "email": "attacker@example.com",
            "username": "attacker",
            "password": "StrongPassword123!",
            "role": "admin",
            "is_staff": True,
            "is_superuser": True,
        }
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        user = User.objects.get(email="attacker@example.com")
        assert user.role == User.Role.USER
        assert user.is_staff is False
        assert user.is_superuser is False
        assert user.is_admin is False

    def test_register_duplicate_email_fails_with_400(self):
        User.objects.create_user(
            username="existing",
            email="dup@example.com",
            password="StrongPassword123!",
        )
        payload = {
            "email": "dup@example.com",
            "username": "newuser",
            "password": "StrongPassword123!",
        }
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in response.data

    def test_register_weak_password_or_invalid_email_fails_with_400(self):
        response = self.client.post(
            self.url,
            {"email": "not-an-email", "password": "123"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "error" in response.data


@pytest.mark.django_db
class TestUserLoginAndProtectedAccess:
    """Tests for POST /api/auth/login, /api/auth/me, and JWT enforcement."""

    def setup_method(self):
        self.client = APIClient()
        self.login_url = "/api/auth/login"
        self.me_url = "/api/auth/me"
        self.user = User.objects.create_user(
            username="regular",
            email="user@example.com",
            password="StrongPassword123!",
            first_name="Regular",
            last_name="User",
        )
        self.admin = User.objects.create_user(
            username="adminuser",
            email="admin@example.com",
            password="AdminPassword123!",
            role=User.Role.ADMIN,
            is_staff=True,
        )

    def test_login_valid_user_returns_jwt_tokens_and_profile(self):
        response = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "StrongPassword123!"},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data
        assert response.data["user"]["email"] == "user@example.com"
        assert response.data["user"]["is_admin"] is False

    def test_login_admin_returns_is_admin_true(self):
        response = self.client.post(
            self.login_url,
            {"email": "admin@example.com", "password": "AdminPassword123!"},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["user"]["is_admin"] is True
        assert response.data["user"]["role"] == "admin"

    def test_login_invalid_password_returns_401(self):
        response = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "WrongPassword!"},
            format="json",
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_missing_credentials_returns_400(self):
        response = self.client.post(self.login_url, {}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_me_requires_authentication_and_returns_profile_with_jwt(self):
        unauth = self.client.get(self.me_url)
        assert unauth.status_code == status.HTTP_401_UNAUTHORIZED

        login_resp = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        token = login_resp.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        authed = self.client.get(self.me_url)
        assert authed.status_code == status.HTTP_200_OK
        assert authed.data["email"] == "user@example.com"
