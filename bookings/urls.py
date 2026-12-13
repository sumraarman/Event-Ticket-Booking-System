"""URL routes for bookings endpoints."""

from django.urls import path

from .views import BookEventTicketsView, CancelBookingView, MyBookingsListView

urlpatterns = [
    path("events/<int:event_id>/book", BookEventTicketsView.as_view(), name="event-book"),
    path("bookings/me", MyBookingsListView.as_view(), name="bookings-me"),
    path("bookings/<int:booking_id>/cancel", CancelBookingView.as_view(), name="booking-cancel"),
]
