"""What the API accepts and returns. See docs/api.md for the frontend view.

Times
-----
People type event times in New York time (the form says "Start time (New
York)"). The form sends `date`, `start_time` and optionally `end_time`, and the
server turns them into UTC `start_at` and `end_at` for the database.

Responses carry both:
- `start_at` / `end_at` in UTC, for showing the time in the viewer's own zone.
- `date` / `start_time` / `end_time` in New York time, for the calendar,
  the review screen and the edit form, so React never has to do the math.

Sending `start_at` (ISO 8601 with an offset) instead of `date` + `start_time`
still works, for scripts and older clients.
"""

from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import EVENT_TIMEZONE, MAX_PRICE, Category, Event, validate_web_link

EVENT_TZ = ZoneInfo(EVENT_TIMEZONE)

# "15:00" is the main format. "3:00 PM" and "3:00PM" are accepted too, so a
# form with an AM/PM switch can send what it shows.
TIME_INPUT_FORMATS = ["%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p"]
TIME_OUTPUT_FORMAT = "%H:%M"

TIME_FIELDS = ("date", "start_time", "end_time")
ISO_FIELDS = ("start_at", "end_at")


def utc_datetime(**kwargs):
    """A datetime field that always speaks UTC, like the database.

    A value sent without an offset is read as UTC, so always send one,
    like 2026-12-01T18:00:00Z.
    """
    return serializers.DateTimeField(default_timezone=dt_timezone.utc, **kwargs)


def to_event_tz(value):
    return timezone.localtime(value, EVENT_TZ) if value else None


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class EventTimesMixin(serializers.Serializer):
    """Adds the New York date and times to an event response."""

    date = serializers.SerializerMethodField(help_text="Start date in New York time, YYYY-MM-DD.")
    start_time = serializers.SerializerMethodField(help_text="Start time in New York time, 24-hour HH:MM.")
    end_time = serializers.SerializerMethodField(
        help_text="End time in New York time, 24-hour HH:MM, or null."
    )
    timezone = serializers.SerializerMethodField(help_text='Always "America/New_York" in v1.0.')

    @extend_schema_field(OpenApiTypes.DATE)
    def get_date(self, event):
        return to_event_tz(event.start_at).date().isoformat()

    @extend_schema_field(serializers.CharField())
    def get_start_time(self, event):
        return to_event_tz(event.start_at).strftime(TIME_OUTPUT_FORMAT)

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_end_time(self, event):
        end = to_event_tz(event.end_at)
        return end.strftime(TIME_OUTPUT_FORMAT) if end else None

    @extend_schema_field(serializers.CharField())
    def get_timezone(self, _event):
        return EVENT_TIMEZONE


class PriceMixin(serializers.Serializer):
    price = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        coerce_to_string=False,
        read_only=True,
        help_text="Ticket price in US dollars. 0 means free.",
    )
    price_label = serializers.CharField(
        read_only=True, help_text='Ready to show: "Free" or a price like "$6.00".'
    )


class EventSerializer(EventTimesMixin, PriceMixin, serializers.ModelSerializer):
    """One event as the public calendar and event details page see it.

    Never includes manage_key, ref_number or submitter_email.
    """

    start_at = utc_datetime(read_only=True)
    end_at = utc_datetime(read_only=True)
    categories = CategorySerializer(many=True, read_only=True)
    submitter_name = serializers.SerializerMethodField(
        help_text='The submitter\'s name, or "Anonymous" when they left it blank.'
    )

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "status",
            "start_at",
            "end_at",
            "date",
            "start_time",
            "end_time",
            "timezone",
            "attendance_mode",
            "price",
            "price_label",
            "event_link",
            "description",
            "categories",
            "submitter_name",
        ]

    @extend_schema_field(serializers.CharField())
    def get_submitter_name(self, event):
        return event.submitter_name or "Anonymous"


class EventPreviewSerializer(EventTimesMixin, serializers.ModelSerializer):
    """The short version for the landing page list, shown before the rules.

    Full details (link, description, price) stay behind the rules.
    """

    start_at = utc_datetime(read_only=True)
    categories = CategorySerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "status",
            "start_at",
            "date",
            "start_time",
            "timezone",
            "attendance_mode",
            "categories",
        ]


class EventCreateSerializer(serializers.ModelSerializer):
    """Validates a new submission. Status is never taken from the request."""

    categories = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        allow_empty=False,
        error_messages={"empty": "Choose at least one category."},
        help_text="Category ids from GET /api/categories/. At least one.",
    )

    # The form's way to send the time: New York date and clock times.
    date = serializers.DateField(
        required=False,
        write_only=True,
        help_text="Start date in New York time, YYYY-MM-DD.",
    )
    start_time = serializers.TimeField(
        required=False,
        write_only=True,
        input_formats=TIME_INPUT_FORMATS,
        help_text='Start time in New York time. "15:00" or "3:00 PM".',
    )
    end_time = serializers.TimeField(
        required=False,
        allow_null=True,
        write_only=True,
        input_formats=TIME_INPUT_FORMATS,
        help_text='Optional end time on the same day, New York time. "17:00" or "5:00 PM".',
    )

    # The other way: exact UTC instants. Use one way or the other, not both.
    start_at = utc_datetime(
        required=False, help_text="Alternative to date + start_time: ISO 8601 with an offset."
    )
    end_at = utc_datetime(
        required=False, allow_null=True, help_text="Alternative to end_time: ISO 8601 with an offset."
    )

    event_link = serializers.URLField(
        max_length=500,
        validators=[validate_web_link],
        help_text='"Where to find the event?" Must start with http:// or https://.',
    )
    price = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        min_value=0,
        max_value=MAX_PRICE,
        required=False,
        allow_null=True,
        coerce_to_string=False,
        help_text="US dollars, like 6 or 6.00. Leave out, or send 0 or null, for a free event.",
        error_messages={
            "min_value": "The price can't be negative.",
            "max_value": "The price must be $9,999.99 or less.",
            "max_digits": "The price must be $9,999.99 or less.",
            "max_whole_digits": "The price must be $9,999.99 or less.",
            "max_decimal_places": "Use at most 2 digits after the point, like 6.50.",
            "invalid": "Enter a price like 6.00, or leave it empty for a free event.",
        },
    )

    # The spam trap. The form renders it hidden and sends "". The view checks
    # it before this serializer runs; here it is only so the spec lists it.
    fax_number = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
        help_text='Spam trap. Render it hidden and always send "". See docs/api.md.',
    )

    class Meta:
        model = Event
        fields = [
            "title",
            "submitter_email",
            "submitter_name",
            "date",
            "start_time",
            "end_time",
            "start_at",
            "end_at",
            "attendance_mode",
            "price",
            "event_link",
            "description",
            "categories",
            "fax_number",
        ]

    def to_internal_value(self, data):
        # DRF stops before validate() when any field fails, so a form sent
        # with no time would not say the time is missing. Add it here, so
        # one submit shows every missing box at once.
        try:
            return super().to_internal_value(data)
        except serializers.ValidationError as error:
            if (
                self.instance is None
                and isinstance(data, dict)
                and isinstance(error.detail, dict)
                and not data.get("start_at")
            ):
                for name in ("date", "start_time"):
                    if data.get(name) in (None, ""):
                        error.detail.setdefault(name, [serializers.ErrorDetail("This field is required.", code="required")])
            raise

    def validate_price(self, value):
        # Blank or null means free, so the form can leave the box empty.
        return value or 0

    # -- Times ---------------------------------------------------------------

    def _saved_local_times(self):
        """The saved event's New York date and times, for partial edits."""
        if self.instance is None:
            return {}
        start = to_event_tz(self.instance.start_at)
        end = to_event_tz(self.instance.end_at)
        return {
            "date": start.date(),
            "start_time": start.time(),
            "end_time": end.time() if end else None,
        }

    def resolve_times(self, attrs):
        """Turn date + start_time + end_time into start_at and end_at.

        Returns the names of the fields to blame for time errors, so a
        message lands next to the box the person actually filled in.
        """
        sent_local = [name for name in TIME_FIELDS if name in attrs]
        sent_iso = [name for name in ISO_FIELDS if name in attrs]
        if sent_local and sent_iso:
            raise serializers.ValidationError(
                {"start_at": "Send either date and start_time, or start_at, not both."}
            )

        if sent_local:
            local = {**self._saved_local_times(), **{n: attrs.pop(n) for n in sent_local}}
            missing = {
                name: "This field is required."
                for name in ("date", "start_time")
                if local.get(name) is None
            }
            if missing:
                raise serializers.ValidationError(missing)
            attrs["start_at"] = datetime.combine(local["date"], local["start_time"], tzinfo=EVENT_TZ)
            end_time = local.get("end_time")
            attrs["end_at"] = (
                datetime.combine(local["date"], end_time, tzinfo=EVENT_TZ) if end_time else None
            )
            return {"start": "start_time", "end": "end_time"}

        if self.instance is None and "start_at" not in attrs:
            raise serializers.ValidationError(
                {"date": "This field is required.", "start_time": "This field is required."}
            )
        return {"start": "start_at", "end": "end_at"}

    def check_start_in_future(self, attrs, field):
        start_at = attrs.get("start_at")
        if start_at is None:
            return
        # An unchanged start time is fine even if it has passed. Otherwise
        # nobody could fix the description of an event that already started.
        if self.instance is not None and start_at == self.instance.start_at:
            return
        if start_at <= timezone.now():
            raise serializers.ValidationError({field: "The event start must be in the future."})

    def validate(self, attrs):
        attrs.pop("fax_number", None)
        blame = self.resolve_times(attrs)
        self.check_start_in_future(attrs, blame["start"])

        # With a partial edit, compare against the saved values for any
        # field that was not sent.
        start_at = attrs.get("start_at", getattr(self.instance, "start_at", None))
        end_at = attrs["end_at"] if "end_at" in attrs else getattr(self.instance, "end_at", None)
        if end_at and start_at and end_at <= start_at:
            raise serializers.ValidationError(
                {blame["end"]: "The end time must be after the start time."}
            )
        return attrs

    def preview(self):
        """The validated event as the review screen should show it. Saves nothing."""
        data = self.validated_data
        start_at, end_at = data["start_at"], data.get("end_at")
        price = data.get("price") or 0
        start_local, end_local = to_event_tz(start_at), to_event_tz(end_at)
        return {
            "title": data["title"],
            "submitter_email": data["submitter_email"],
            "submitter_name": data.get("submitter_name", ""),
            "start_at": serializers.DateTimeField(default_timezone=dt_timezone.utc).to_representation(start_at),
            "end_at": (
                serializers.DateTimeField(default_timezone=dt_timezone.utc).to_representation(end_at)
                if end_at
                else None
            ),
            "date": start_local.date().isoformat(),
            "start_time": start_local.strftime(TIME_OUTPUT_FORMAT),
            "end_time": end_local.strftime(TIME_OUTPUT_FORMAT) if end_local else None,
            "timezone": EVENT_TIMEZONE,
            "attendance_mode": data["attendance_mode"],
            "price": float(price),
            "price_label": Event(price=price).price_label,
            "event_link": data["event_link"],
            "description": data.get("description", ""),
            "categories": CategorySerializer(
                sorted(data["categories"], key=lambda c: c.name), many=True
            ).data,
        }


class EventCreatedSerializer(EventSerializer):
    """The response to a successful submit. Adds the reference number."""

    class Meta(EventSerializer.Meta):
        fields = EventSerializer.Meta.fields + ["ref_number"]


class EventReviewSerializer(serializers.Serializer):
    """Documents `event` in the validate answer: the event as it will be saved."""

    title = serializers.CharField()
    submitter_email = serializers.EmailField()
    submitter_name = serializers.CharField(allow_blank=True)
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField(allow_null=True)
    date = serializers.DateField()
    start_time = serializers.CharField(help_text="New York time, HH:MM.")
    end_time = serializers.CharField(allow_null=True, help_text="New York time, HH:MM, or null.")
    timezone = serializers.CharField()
    attendance_mode = serializers.ChoiceField(choices=Event.AttendanceMode.choices)
    price = serializers.FloatField()
    price_label = serializers.CharField()
    event_link = serializers.URLField()
    description = serializers.CharField(allow_blank=True)
    categories = CategorySerializer(many=True)


class EventValidateResponseSerializer(serializers.Serializer):
    """Documents the validate endpoint's answer for the OpenAPI spec."""

    valid = serializers.BooleanField()
    event = EventReviewSerializer()


class CalendarDaySerializer(serializers.Serializer):
    date = serializers.DateField(help_text="A day in New York time.")
    count = serializers.IntegerField(help_text="Pending + approved events that start that day.")


class CalendarDaysResponseSerializer(serializers.Serializer):
    month = serializers.CharField(help_text="YYYY-MM")
    timezone = serializers.CharField()
    days = CalendarDaySerializer(many=True)


class EventManageSerializer(EventTimesMixin, PriceMixin, serializers.ModelSerializer):
    """What the owner sees through their secret link.

    The owner already knows their own email, name and reference number, so
    these are included. The manage key itself is never sent back.
    """

    start_at = utc_datetime(read_only=True)
    end_at = utc_datetime(read_only=True)
    categories = CategorySerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "ref_number",
            "title",
            "status",
            "submitter_email",
            "submitter_name",
            "start_at",
            "end_at",
            "date",
            "start_time",
            "end_time",
            "timezone",
            "attendance_mode",
            "price",
            "price_label",
            "event_link",
            "description",
            "categories",
        ]


class EventManageUpdateSerializer(EventCreateSerializer):
    """Validates an edit. Only some fields can change.

    The email, reference number and status are not editable here. Used with
    partial=True, so the owner can send just the fields they changed.
    """

    class Meta(EventCreateSerializer.Meta):
        fields = [f for f in EventCreateSerializer.Meta.fields if f != "submitter_email"]

    def changed_fields(self):
        """Names of the validated fields whose value differs from what is saved."""
        changed = []
        for name, value in self.validated_data.items():
            if name == "categories":
                if {c.pk for c in value} != {c.pk for c in self.instance.categories.all()}:
                    changed.append(name)
            elif value != getattr(self.instance, name):
                changed.append(name)
        return changed
