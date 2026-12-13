"""Serializers for user registration, login, and profile representation."""

import re
import uuid

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Public representation of an authenticated user (never includes password)."""

    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "role",
            "is_admin",
        )
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    """Validate and create a new regular user account."""

    email = serializers.EmailField(max_length=254)
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    name = serializers.CharField(max_length=300, required=False, allow_blank=True, write_only=True)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_username(self, value: str) -> str:
        cleaned = value.strip()
        if cleaned and User.objects.filter(username__iexact=cleaned).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return cleaned

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def _generate_unique_username(self, email: str) -> str:
        base = re.sub(r"[^a-zA-Z0-9_.-]", "", email.split("@")[0]) or "user"
        base = base[:120]
        candidate = base
        while User.objects.filter(username__iexact=candidate).exists():
            candidate = f"{base}_{uuid.uuid4().hex[:6]}"
        return candidate

    def create(self, validated_data: dict) -> User:
        full_name = validated_data.pop("name", "").strip()
        first_name = validated_data.get("first_name", "").strip()
        last_name = validated_data.get("last_name", "").strip()

        if full_name and not (first_name or last_name):
            parts = full_name.split(None, 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else ""

        email = validated_data["email"]
        username = validated_data.get("username", "").strip() or self._generate_unique_username(
            email
        )

        try:
            # Always force regular user role on public registration
            return User.objects.create_user(
                username=username,
                email=email,
                password=validated_data["password"],
                first_name=first_name,
                last_name=last_name,
                role=User.Role.USER,
            )
        except IntegrityError as exc:
            raise serializers.ValidationError("Account with those details already exists.") from exc


class LoginSerializer(serializers.Serializer):
    """Validate credentials and issue JWT access & refresh tokens."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs: dict) -> dict:
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password", "")

        matched_user = User.objects.filter(email__iexact=email).first()
        user = (
            authenticate(
                request=self.context.get("request"),
                username=matched_user.email,
                password=password,
            )
            if matched_user
            else None
        )

        if user is None or not user.is_active:
            raise AuthenticationFailed("Invalid email or password.")

        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        }


class AuthTokenResponseSerializer(serializers.Serializer):
    """OpenAPI schema helper for auth responses."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()
