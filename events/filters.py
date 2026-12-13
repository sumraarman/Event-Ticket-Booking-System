"""Query filtering and validation for event listing and search endpoints."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db.models import Q, QuerySet
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Event


def _parse_date(raw: str | None, param_name: str) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValidationError(
            {param_name: [f"Invalid date format for '{param_name}'. Use YYYY-MM-DD."]}
        ) from exc


def _parse_decimal(raw: str | None, param_name: str) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        value = Decimal(raw.strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(
            {param_name: [f"Invalid numeric value for '{param_name}'."]}
        ) from exc
    if value < 0:
        raise ValidationError({param_name: [f"'{param_name}' cannot be negative."]})
    return value


def get_base_events_queryset(*, include_past: bool = False) -> QuerySet[Event]:
    """Return events ordered chronologically, excluding past events by default."""
    qs = Event.objects.all()
    if not include_past:
        qs = qs.filter(event_datetime__gt=timezone.now())
    return qs.order_by("event_datetime", "id")


def search_events_queryset(params, *, include_past: bool = False) -> QuerySet[Event]:
    """Apply multi-criteria search filters (name, venue, category, date range, price range)."""
    qs = get_base_events_queryset(include_past=include_past)

    q = (params.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(venue__icontains=q)
            | Q(event_code__icontains=q)
            | Q(category__icontains=q)
        )

    name = (params.get("name") or "").strip()
    if name:
        qs = qs.filter(name__icontains=name)

    venue = (params.get("venue") or "").strip()
    if venue:
        qs = qs.filter(venue__icontains=venue)

    category = (params.get("category") or "").strip()
    if category:
        qs = qs.filter(category__iexact=category)

    start_date = _parse_date(params.get("start_date"), "start_date")
    end_date = _parse_date(params.get("end_date"), "end_date")
    if start_date and end_date and start_date > end_date:
        raise ValidationError({"date_range": ["start_date cannot be later than end_date."]})
    if start_date:
        qs = qs.filter(event_datetime__date__gte=start_date)
    if end_date:
        qs = qs.filter(event_datetime__date__lte=end_date)

    min_price = _parse_decimal(params.get("min_price"), "min_price")
    max_price = _parse_decimal(params.get("max_price"), "max_price")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValidationError({"price_range": ["min_price cannot exceed max_price."]})
    if min_price is not None:
        qs = qs.filter(ticket_price__gte=min_price)
    if max_price is not None:
        qs = qs.filter(ticket_price__lte=max_price)

    return qs
