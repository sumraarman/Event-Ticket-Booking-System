"""API views for ticket booking, listing user bookings, and cancelling bookings."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Booking
from .serializers import BookingSerializer, BookTicketsSerializer
from .services import book_tickets, cancel_booking


class BookEventTicketsView(APIView):
    """Book one or more tickets for an upcoming event."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=BookTicketsSerializer,
        responses={201: BookingSerializer},
        tags=["Bookings"],
    )
    def post(self, request, event_id: int):
        serializer = BookTicketsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = book_tickets(
            user=request.user,
            event_id=event_id,
            ticket_count=serializer.validated_data["tickets"],
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class MyBookingsListView(APIView):
    """Return all bookings belonging to the currently authenticated user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: BookingSerializer(many=True)}, tags=["Bookings"])
    def get(self, request):
        bookings = Booking.objects.filter(user=request.user).select_related("event", "user")
        return Response(BookingSerializer(bookings, many=True).data, status=status.HTTP_200_OK)


class CancelBookingView(APIView):
    """Cancel an existing confirmed booking owned by the user before the event starts."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={200: BookingSerializer},
        tags=["Bookings"],
    )
    def post(self, request, booking_id: int):
        booking = cancel_booking(user=request.user, booking_id=booking_id)
        return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)
