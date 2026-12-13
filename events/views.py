"""API views for listing, searching, creating, updating, deleting events and adding seats."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole

from .filters import get_base_events_queryset, search_events_queryset
from .models import Event
from .serializers import AddSeatsSerializer, EventSerializer
from .services import add_seats_to_event, create_event, update_event


class EventListCreateView(APIView):
    """List upcoming events (GET) or create a new event (POST, Admin only)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminRole()]
        return [IsAuthenticated()]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="include_past",
                type=OpenApiTypes.BOOL,
                required=False,
                description="Admin-only flag to include past events.",
            )
        ],
        responses={200: EventSerializer(many=True)},
        tags=["Events"],
    )
    def get(self, request):
        include_past = (
            request.user.is_admin
            and request.query_params.get("include_past", "").lower() == "true"
        )
        events = get_base_events_queryset(include_past=include_past)
        return Response(EventSerializer(events, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        request=EventSerializer,
        responses={201: EventSerializer},
        tags=["Events"],
    )
    def post(self, request):
        serializer = EventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = create_event(serializer.validated_data)
        return Response(EventSerializer(event).data, status=status.HTTP_201_CREATED)


class EventSearchView(APIView):
    """Search upcoming events by name, venue, category, date range, or price range."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, required=False),
            OpenApiParameter("name", OpenApiTypes.STR, required=False),
            OpenApiParameter("venue", OpenApiTypes.STR, required=False),
            OpenApiParameter("category", OpenApiTypes.STR, required=False),
            OpenApiParameter("start_date", OpenApiTypes.DATE, required=False),
            OpenApiParameter("end_date", OpenApiTypes.DATE, required=False),
            OpenApiParameter("min_price", OpenApiTypes.NUMBER, required=False),
            OpenApiParameter("max_price", OpenApiTypes.NUMBER, required=False),
        ],
        responses={200: EventSerializer(many=True)},
        tags=["Events"],
    )
    def get(self, request):
        include_past = (
            request.user.is_admin
            and request.query_params.get("include_past", "").lower() == "true"
        )
        events = search_events_queryset(request.query_params, include_past=include_past)
        return Response(EventSerializer(events, many=True).data, status=status.HTTP_200_OK)


class EventDetailView(APIView):
    """Retrieve, update (Admin only), or delete (Admin only) a specific event."""

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def _get_event(self, event_id: int) -> Event:
        try:
            return Event.objects.get(pk=event_id)
        except Event.DoesNotExist as exc:
            raise NotFound("Event not found.") from exc

    @extend_schema(responses={200: EventSerializer}, tags=["Events"])
    def get(self, request, event_id: int):
        event = self._get_event(event_id)
        return Response(EventSerializer(event).data, status=status.HTTP_200_OK)

    @extend_schema(request=EventSerializer, responses={200: EventSerializer}, tags=["Events"])
    def put(self, request, event_id: int):
        event = self._get_event(event_id)
        serializer = EventSerializer(instance=event, data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = update_event(event, serializer.validated_data)
        return Response(EventSerializer(updated).data, status=status.HTTP_200_OK)

    @extend_schema(request=EventSerializer, responses={200: EventSerializer}, tags=["Events"])
    def patch(self, request, event_id: int):
        event = self._get_event(event_id)
        serializer = EventSerializer(instance=event, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_event(event, serializer.validated_data)
        return Response(EventSerializer(updated).data, status=status.HTTP_200_OK)

    @extend_schema(responses={204: None}, tags=["Events"])
    def delete(self, request, event_id: int):
        event = self._get_event(event_id)
        event.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventAddSeatsView(APIView):
    """Add seats to an event (Admin only)."""

    permission_classes = [IsAdminRole]

    @extend_schema(
        request=AddSeatsSerializer,
        responses={200: EventSerializer},
        tags=["Events"],
    )
    def post(self, request, event_id: int):
        serializer = AddSeatsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = add_seats_to_event(
            event_id=event_id,
            seats=serializer.validated_data["seats"],
        )
        return Response(EventSerializer(event).data, status=status.HTTP_200_OK)
