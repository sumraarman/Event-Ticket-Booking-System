"""URL routes for events endpoints."""

from django.urls import path

from .views import (
    EventAddSeatsView,
    EventDetailView,
    EventListCreateView,
    EventSearchView,
)

urlpatterns = [
    path("events", EventListCreateView.as_view(), name="event-list-create"),
    path("events/search", EventSearchView.as_view(), name="event-search"),
    path("events/<int:event_id>", EventDetailView.as_view(), name="event-detail"),
    path("events/<int:event_id>/add-seats", EventAddSeatsView.as_view(), name="event-add-seats"),
]
