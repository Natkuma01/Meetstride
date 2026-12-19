import uuid
from datetime import date as date_cls, datetime, time, timedelta, timezone as dt_timezone

from django.conf import settings
from django.db.models import Count
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_admin_event_edited_email, send_submission_emails
from .models import Category, Event, generate_reference_number
from .serializers import (
    EVENT_TZ,
    CalendarDaysResponseSerializer,
    CategorySerializer,
    EventCreatedSerializer,
    EventCreateSerializer,
    EventManageSerializer,
    EventManageUpdateSerializer,
    EventValidateResponseSerializer,
    EventPreviewSerializer,
    EventSerializer,
)
from .throttles import EventSubmitThrottle, ManageThrottle

# Rejected and cancelled events never reach the public calendar.
PUBLIC_STATUSES = [Event.Status.PENDING, Event.Status.APPROVED]

# Name of the hidden spam-trap field. The frontend must render it hidden
# and leave it empty (see docs/api.md).
HONEYPOT_FIELD = "fax_number"

MAX_LIST_LIMIT = 100

ERROR_RESPONSES = {
    400: OpenApiResponse(description="Bad input. The body maps each field or query parameter to a list of messages."),
}


def public_events():
    return Event.objects.filter(status__in=PUBLIC_STATUSES).prefetch_related("categories")


def parse_range_value(name, raw, end_of_day=False):
    """Accept an ISO datetime with offset, or a plain date read as UTC."""
    # Check for a plain date first. Python 3.11+ would otherwise read
    # "2026-12-01" as a datetime with no timezone.
    day = parse_date(raw)
    if day is not None:
        return datetime.combine(day, time.max if end_of_day else time.min, tzinfo=dt_timezone.utc)
    value = parse_datetime(raw)
    if value is None:
        raise ValidationError({name: "Use an ISO date or datetime, like 2026-12-01."})
    if value.tzinfo is None:
        raise ValidationError({name: "Include a timezone offset, like 2026-12-01T00:00:00Z."})
    return value


def parse_month(raw, name="month"):
    """"2026-12" -> (first instant, first instant of next month), New York time."""
    try:
        first = datetime.strptime(raw, "%Y-%m").date()
    except (TypeError, ValueError):
        raise ValidationError({name: "Use a month like 2026-12."}) from None
    following = date_cls(first.year + first.month // 12, first.month % 12 + 1, 1)
    return (
        datetime.combine(first, time.min, tzinfo=EVENT_TZ),
        datetime.combine(following, time.min, tzinfo=EVENT_TZ),
    )


def parse_new_york_day(raw, name="date"):
    day = parse_date(raw or "")
    if day is None:
        raise ValidationError({name: "Use a date like 2026-12-12."})
    start = datetime.combine(day, time.min, tzinfo=EVENT_TZ)
    return start, datetime.combine(day + timedelta(days=1), time.min, tzinfo=EVENT_TZ)


def parse_limit(raw, default=None):
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if not 1 <= value <= MAX_LIST_LIMIT:
        raise ValidationError({"limit": f"Use a whole number from 1 to {MAX_LIST_LIMIT}."})
    return value


def filter_events(events, params):
    """Applies the shared calendar filters. Raises a 400 on a bad value."""
    if params.get("category"):
        try:
            ids = [int(part) for part in params["category"].split(",") if part.strip()]
        except ValueError:
            raise ValidationError({"category": "Use category ids, like 1 or 1,3."}) from None
        events = events.filter(categories__id__in=ids).distinct()

    mode = params.get("attendance_mode")
    if mode:
        if mode not in Event.AttendanceMode.values:
            raise ValidationError({"attendance_mode": "Use in_person or virtual."})
        events = events.filter(attendance_mode=mode)
    return events


# Query parameters, written once for the OpenAPI spec.
CATEGORY_PARAM = OpenApiParameter(
    "category", str, description="Only events in any of these category ids, comma separated, like 1,3."
)
MODE_PARAM = OpenApiParameter("attendance_mode", str, enum=Event.AttendanceMode.values)
MONTH_PARAM = OpenApiParameter("month", str, description="A month in New York time, like 2026-12.")
LIMIT_PARAM = OpenApiParameter("limit", int, description=f"At most this many events (1 to {MAX_LIST_LIMIT}).")


class CategoryListView(ListAPIView):
    """The categories for the Add Event form and the calendar filter."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class EventListCreateView(APIView):
    @extend_schema(
        summary="List calendar events",
        description=(
            "Pending and approved events. Rejected and cancelled events never appear. "
            "Soonest first, except when=past, which is most recent first. Filters combine."
        ),
        parameters=[
            OpenApiParameter("when", str, enum=["upcoming", "past"], description="upcoming: not ended yet. past: already ended."),
            MONTH_PARAM,
            OpenApiParameter("date", OpenApiTypes.DATE, description="Only events that start on this New York day, like 2026-12-12."),
            OpenApiParameter("start", str, description="Starts on or after this ISO date or datetime (a plain date is UTC)."),
            OpenApiParameter("end", str, description="Starts on or before this ISO date or datetime (a plain date includes that whole UTC day)."),
            CATEGORY_PARAM,
            MODE_PARAM,
            LIMIT_PARAM,
        ],
        responses={200: EventSerializer(many=True), **ERROR_RESPONSES},
    )
    def get(self, request):
        params = request.query_params
        events = filter_events(public_events(), params)
        ordering = ["start_at", "title"]

        when = params.get("when")
        if when:
            ends = Coalesce("end_at", "start_at")
            now = timezone.now()
            if when == "upcoming":
                events = events.alias(ends=ends).filter(ends__gte=now)
            elif when == "past":
                events = events.alias(ends=ends).filter(ends__lt=now)
                ordering = ["-start_at", "title"]
            else:
                raise ValidationError({"when": "Use upcoming or past."})

        if params.get("month"):
            first, following = parse_month(params["month"])
            events = events.filter(start_at__gte=first, start_at__lt=following)
        if params.get("date"):
            first, following = parse_new_york_day(params["date"])
            events = events.filter(start_at__gte=first, start_at__lt=following)
        if params.get("start"):
            events = events.filter(start_at__gte=parse_range_value("start", params["start"]))
        if params.get("end"):
            events = events.filter(start_at__lte=parse_range_value("end", params["end"], end_of_day=True))

        events = events.order_by(*ordering)
        limit = parse_limit(params.get("limit"))
        if limit:
            events = events[:limit]
        return Response(EventSerializer(events, many=True).data)

    def get_throttles(self):
        # Only submitting is limited. Reading the calendar is not.
        if self.request.method == "POST":
            return [EventSubmitThrottle()]
        return []

    @extend_schema(
        summary="Submit a new event",
        description=(
            "Saves the event as Pending and sends the receipt and admin emails. "
            "Include the hidden fax_number field as an empty string (spam trap). "
            "Limited to EVENT_SUBMIT_RATE per visitor address; over the limit returns 429."
        ),
        request=EventCreateSerializer,
        responses={
            201: EventCreatedSerializer,
            **ERROR_RESPONSES,
            429: OpenApiResponse(description="Too many submissions. See the Retry-After header."),
        },
    )
    def post(self, request):
        # Honeypot: real visitors never see this field, so it stays empty.
        # Bots fill in every box they find. We answer with a fake success so
        # the bot thinks it worked and does not try a new trick.
        if isinstance(request.data, dict) and request.data.get(HONEYPOT_FIELD):
            return Response(
                {"status": Event.Status.PENDING, "ref_number": generate_reference_number()},
                status=status.HTTP_201_CREATED,
            )

        serializer = EventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = serializer.save()
        send_submission_emails(event)
        return Response(EventCreatedSerializer(event).data, status=status.HTTP_201_CREATED)


class EventDetailView(APIView):
    @extend_schema(
        summary="One event, for the event details page",
        responses={
            200: EventSerializer,
            404: OpenApiResponse(description="No such event, or it was rejected or cancelled. Show the unavailable-event state."),
        },
    )
    def get(self, request, pk):
        event = public_events().filter(pk=pk).first()
        if event is None:
            raise NotFound("This event is not available.")
        return Response(EventSerializer(event).data)


class UpcomingEventsView(APIView):
    @extend_schema(
        summary="Upcoming events preview for the landing page",
        description=(
            "Approved events that have not ended, soonest first. Short entries only (no link, "
            "description or price), so the landing page can list them before the visitor "
            "agrees to the rules."
        ),
        parameters=[OpenApiParameter("limit", int, description=f"How many, 1 to {MAX_LIST_LIMIT}. Default 5.")],
        responses={200: EventPreviewSerializer(many=True), **ERROR_RESPONSES},
    )
    def get(self, request):
        limit = parse_limit(request.query_params.get("limit"), default=5)
        # Approved only: visitors see this list before anything else, so
        # nothing unreviewed belongs on it. The calendar still shows Pending.
        events = (
            Event.objects.filter(status=Event.Status.APPROVED)
            .prefetch_related("categories")
            .alias(ends=Coalesce("end_at", "start_at"))
            .filter(ends__gte=timezone.now())
            .order_by("start_at", "title")[:limit]
        )
        return Response(EventPreviewSerializer(events, many=True).data)


class EventValidateView(APIView):
    @extend_schema(
        summary="Check a submission without saving it (the Review step)",
        description=(
            "Runs every check that submit runs. 200 means the review screen can be shown, "
            "and `event` holds the values as they will be saved (New York date and times, "
            "UTC instants, category names, price label). Nothing is saved and no email is sent. "
            "400 has the same field errors as submit."
        ),
        request=EventCreateSerializer,
        responses={200: EventValidateResponseSerializer, **ERROR_RESPONSES},
    )
    def post(self, request):
        serializer = EventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"valid": True, "event": serializer.preview()})


class CalendarDaysView(APIView):
    @extend_schema(
        summary="Which days in a month have events (the dots on the month picker)",
        parameters=[
            OpenApiParameter("month", str, required=True, description="A month in New York time, like 2026-12."),
            CATEGORY_PARAM,
            MODE_PARAM,
        ],
        responses={200: CalendarDaysResponseSerializer, **ERROR_RESPONSES},
    )
    def get(self, request):
        raw = request.query_params.get("month")
        if not raw:
            raise ValidationError({"month": "This parameter is required, like 2026-12."})
        first, following = parse_month(raw)
        events = filter_events(
            Event.objects.filter(status__in=PUBLIC_STATUSES), request.query_params
        ).filter(start_at__gte=first, start_at__lt=following)
        rows = (
            events.annotate(day=TruncDate("start_at", tzinfo=EVENT_TZ))
            .values("day")
            .annotate(count=Count("id", distinct=True))
            .order_by("day")
        )
        return Response(
            {
                "month": raw,
                "timezone": str(EVENT_TZ),
                "days": [{"date": row["day"].isoformat(), "count": row["count"]} for row in rows],
            }
        )


# --- Edit and cancel with the secret link (SSP-20) --------------------------


class LinkExpired(APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "This link has expired."
    default_code = "link_expired"


class NotChangeable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This event can no longer be changed."
    default_code = "not_changeable"


class ManageBaseView(APIView):
    """Finds the event from the X-Manage-Key header.

    The key goes in a header, not in the URL, so it never lands in server or
    proxy logs. An unknown key and a malformed key look the same (404), so
    nobody can tell which part of a guess was close.
    """

    throttle_classes = [ManageThrottle]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        # The responses hold private details. Never let a browser or proxy keep them.
        add_never_cache_headers(response)
        return response

    def initial(self, request, *args, **kwargs):
        # v1.0 has no self-service editing. The code stays so it can be turned
        # back on with MANAGE_LINK_ENABLED=True in .env.
        if not settings.MANAGE_LINK_ENABLED:
            raise NotFound(
                "Editing by link is turned off. Email the project inbox with your reference number."
            )
        super().initial(request, *args, **kwargs)

    def get_event(self, request):
        raw = request.headers.get("X-Manage-Key", "").strip()
        try:
            key = uuid.UUID(raw)
        except ValueError:
            raise NotFound() from None
        try:
            event = Event.objects.prefetch_related("categories").get(manage_key=key)
        except Event.DoesNotExist:
            raise NotFound() from None

        # The link works until a few days after the event ends.
        ends = event.end_at or event.start_at
        if timezone.now() > ends + timedelta(days=settings.MANAGE_LINK_GRACE_DAYS):
            raise LinkExpired()
        return event

    @staticmethod
    def ensure_changeable(event):
        if event.status == Event.Status.REJECTED:
            raise NotChangeable("A rejected event can't be changed.")
        if event.status == Event.Status.CANCELLED:
            raise NotChangeable("This event was cancelled and can't be changed.")


MANAGE_KEY_PARAM = OpenApiParameter(
    "X-Manage-Key",
    str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="The key from the private link (the part after #). Never put it in the URL.",
)
MANAGE_ERRORS = {
    404: OpenApiResponse(description="Missing or wrong key, or editing by link is turned off (MANAGE_LINK_ENABLED)."),
    409: OpenApiResponse(description="The event is rejected or cancelled."),
    410: OpenApiResponse(description="The link expired."),
    429: OpenApiResponse(description="Too many tries from this address."),
}


@extend_schema(tags=["manage (off in v1.0)"], parameters=[MANAGE_KEY_PARAM])
class ManageEventView(ManageBaseView):
    @extend_schema(summary="Load the owner's event", responses={200: EventManageSerializer, **MANAGE_ERRORS})
    def get(self, request):
        event = self.get_event(request)
        return Response(EventManageSerializer(event).data)

    @extend_schema(
        summary="Edit the owner's event (send only changed fields)",
        request=EventManageUpdateSerializer,
        responses={200: EventManageSerializer, **ERROR_RESPONSES, **MANAGE_ERRORS},
    )
    def patch(self, request):
        event = self.get_event(request)
        self.ensure_changeable(event)
        was_approved = event.status == Event.Status.APPROVED

        serializer = EventManageUpdateSerializer(event, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        # Saving with nothing changed must not knock an approved event back
        # to Pending, so only real changes count.
        if serializer.changed_fields():
            # Any change means the admin needs to look again. The reminder
            # clock starts over too.
            event = serializer.save(status=Event.Status.PENDING, reminder_sent_at=None)
            if was_approved:
                send_admin_event_edited_email(event)

        return Response(EventManageSerializer(event).data)


@extend_schema(tags=["manage (off in v1.0)"], parameters=[MANAGE_KEY_PARAM])
class ManageCancelView(ManageBaseView):
    @extend_schema(summary="Cancel the owner's event", request=None, responses={200: EventManageSerializer, **MANAGE_ERRORS})
    def post(self, request):
        event = self.get_event(request)
        # Cancelling twice is fine and gives the same answer, so only a
        # rejected event is refused here.
        if event.status == Event.Status.REJECTED:
            self.ensure_changeable(event)
        if event.status != Event.Status.CANCELLED:
            event.status = Event.Status.CANCELLED
            event.save(update_fields=["status", "updated_at"])
        return Response(EventManageSerializer(event).data)
