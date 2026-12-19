"""Tests for the v1.0 additions (SSP-34): New York time input, price, event
details, landing preview, review-step validation, calendar filters, the
month-dots endpoint and the OpenAPI spec.
"""

from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Category, Event
from .tests import API_SETTINGS, make_event

UTC = dt_timezone.utc


def form_payload(**overrides):
    """What the Add Event form sends: New York date and times."""
    payload = {
        "title": "Portfolio Feedback Exchange",
        "submitter_email": "host@example.org",
        "date": "2030-12-12",
        "start_time": "15:00",
        "attendance_mode": "in_person",
        "event_link": "https://example.org/portfolio",
        "description": "Bring one portfolio project.",
        "categories": [Category.objects.get(name="Business").pk],
        "fax_number": "",
    }
    payload.update(overrides)
    return payload


def utc(*args):
    return datetime(*args, tzinfo=UTC)


@override_settings(**API_SETTINGS)
class NewYorkTimeInputTests(TestCase):
    url = reverse("event-list-create")

    def setUp(self):
        cache.clear()

    def submit(self, **overrides):
        return self.client.post(self.url, form_payload(**overrides), content_type="application/json")

    def test_winter_time_is_read_as_eastern_standard_time(self):
        response = self.submit(start_time="15:00", end_time="17:30")
        self.assertEqual(response.status_code, 201, response.content)
        event = Event.objects.get()
        self.assertEqual(event.start_at, utc(2030, 12, 12, 20, 0))
        self.assertEqual(event.end_at, utc(2030, 12, 12, 22, 30))
        body = response.json()
        self.assertEqual(body["start_at"], "2030-12-12T20:00:00Z")
        self.assertEqual(
            (body["date"], body["start_time"], body["end_time"], body["timezone"]),
            ("2030-12-12", "15:00", "17:30", "America/New_York"),
        )

    def test_summer_time_is_read_as_eastern_daylight_time(self):
        self.assertEqual(self.submit(date="2030-07-10").status_code, 201)
        self.assertEqual(Event.objects.get().start_at, utc(2030, 7, 10, 19, 0))

    def test_am_pm_times_are_accepted(self):
        response = self.submit(start_time="3:00 PM", end_time="5:00PM")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["start_time"], "15:00")
        self.assertEqual(response.json()["end_time"], "17:00")

    def test_end_time_is_optional(self):
        response = self.submit(end_time=None)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIsNone(response.json()["end_time"])
        self.assertIsNone(response.json()["end_at"])

    def test_end_time_must_be_after_start_time(self):
        response = self.submit(start_time="15:00", end_time="14:00")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"end_time": ["The end time must be after the start time."]})

    def test_past_date_is_blamed_on_the_start_time(self):
        yesterday = (timezone.now() - timedelta(days=1)).date().isoformat()
        response = self.submit(date=yesterday)
        self.assertEqual(response.status_code, 400)
        self.assertIn("start_time", response.json())

    def test_bad_date_and_time_give_field_errors(self):
        response = self.submit(date="12/12/2030", start_time="noon")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"date", "start_time"})

    def test_missing_time_is_reported_with_other_missing_fields(self):
        payload = form_payload()
        for name in ("date", "start_time", "title"):
            payload.pop(name)
        response = self.client.post(self.url, payload, content_type="application/json")
        self.assertEqual(set(response.json()), {"date", "start_time", "title"})

    def test_both_time_styles_at_once_is_refused(self):
        response = self.submit(start_at="2030-12-12T20:00:00Z")
        self.assertEqual(response.status_code, 400)
        self.assertIn("start_at", response.json())

    def test_utc_start_at_still_works(self):
        payload = form_payload(start_at="2030-12-12T20:00:00Z")
        payload.pop("date")
        payload.pop("start_time")
        response = self.client.post(self.url, payload, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["start_time"], "15:00")


@override_settings(**API_SETTINGS)
class PriceTests(TestCase):
    url = reverse("event-list-create")

    def setUp(self):
        cache.clear()

    def submit(self, **overrides):
        return self.client.post(self.url, form_payload(**overrides), content_type="application/json")

    def test_price_defaults_to_free(self):
        body = self.submit().json()
        self.assertEqual((body["price"], body["price_label"]), (0, "Free"))

    def test_null_and_zero_mean_free(self):
        for value in (None, 0, "0", "0.00"):
            with self.subTest(value=value):
                body = self.submit(price=value).json()
                self.assertEqual(body["price_label"], "Free")

    def test_a_paid_event_shows_dollars_and_cents(self):
        for value in (6, "6", "6.00", 6.0):
            with self.subTest(value=value):
                body = self.submit(price=value).json()
                self.assertEqual((body["price"], body["price_label"]), (6.0, "$6.00"))

    def test_large_price_label_has_a_comma(self):
        self.assertEqual(self.submit(price="1250.5").json()["price_label"], "$1,250.50")

    def test_bad_prices_are_refused(self):
        cases = {
            "-1": "The price can't be negative.",
            "10000": "The price must be $9,999.99 or less.",
            "six": "Enter a price like 6.00, or leave it empty for a free event.",
        }
        for value, message in cases.items():
            with self.subTest(value=value):
                response = self.submit(price=value)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["price"], [message])

    def test_list_and_details_include_the_price(self):
        event = make_event(price="12.50")
        listed = self.client.get(self.url).json()[0]
        detail = self.client.get(reverse("event-detail", args=[event.pk])).json()
        for body in (listed, detail):
            self.assertEqual((body["price"], body["price_label"]), (12.5, "$12.50"))


@override_settings(**API_SETTINGS)
class EventDetailTests(TestCase):
    def url(self, pk):
        return reverse("event-detail", args=[pk])

    def test_pending_and_approved_events_can_be_opened(self):
        for status in (Event.Status.PENDING, Event.Status.APPROVED):
            with self.subTest(status=status):
                event = make_event(status=status)
                response = self.client.get(self.url(event.pk))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["status"], status)

    def test_rejected_cancelled_and_missing_events_are_unavailable(self):
        rejected = make_event(status=Event.Status.REJECTED)
        cancelled = make_event(status=Event.Status.CANCELLED)
        for pk in (rejected.pk, cancelled.pk, 999999):
            with self.subTest(pk=pk):
                response = self.client.get(self.url(pk))
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), {"detail": "This event is not available."})

    def test_details_never_expose_secrets(self):
        event = make_event()
        body = self.client.get(self.url(event.pk)).content.decode()
        for secret in (str(event.manage_key), event.ref_number, event.submitter_email):
            self.assertNotIn(secret, body)


@override_settings(**API_SETTINGS)
class UpcomingPreviewTests(TestCase):
    url = reverse("event-upcoming")

    def upcoming(self, **overrides):
        return make_event(status=Event.Status.APPROVED, **overrides)

    def test_shows_five_soonest_future_events_by_default(self):
        self.upcoming(title="Over", start_at=timezone.now() - timedelta(days=1))
        for day in range(7, 0, -1):
            self.upcoming(title=f"Day {day}", start_at=timezone.now() + timedelta(days=day))
        titles = [e["title"] for e in self.client.get(self.url).json()]
        self.assertEqual(titles, ["Day 1", "Day 2", "Day 3", "Day 4", "Day 5"])

    def test_an_event_happening_now_still_counts_as_upcoming(self):
        self.upcoming(
            title="Now",
            start_at=timezone.now() - timedelta(hours=1),
            end_at=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual([e["title"] for e in self.client.get(self.url).json()], ["Now"])

    def test_preview_has_no_full_details(self):
        self.upcoming(description="Secret sauce")
        body = self.client.get(self.url).json()[0]
        self.assertEqual(
            set(body),
            {"id", "title", "status", "start_at", "date", "start_time", "timezone", "attendance_mode", "categories"},
        )

    def test_limit(self):
        for day in range(1, 4):
            self.upcoming(start_at=timezone.now() + timedelta(days=day))
        self.assertEqual(len(self.client.get(self.url, {"limit": 2}).json()), 2)
        self.assertEqual(self.client.get(self.url, {"limit": 0}).status_code, 400)
        self.assertEqual(self.client.get(self.url, {"limit": "lots"}).status_code, 400)

    def test_only_approved_events_are_listed(self):
        for status in Event.Status.values:
            make_event(title=status, status=status)
        self.assertEqual([e["title"] for e in self.client.get(self.url).json()], ["approved"])


@override_settings(**API_SETTINGS)
class ValidateStepTests(TestCase):
    url = reverse("event-validate")

    def setUp(self):
        cache.clear()

    def test_valid_form_returns_what_will_be_saved_and_saves_nothing(self):
        response = self.client.post(
            self.url, form_payload(end_time="5:00 PM", price="6"), content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertTrue(body["valid"])
        event = body["event"]
        self.assertEqual(event["start_at"], "2030-12-12T20:00:00Z")
        self.assertEqual((event["date"], event["start_time"], event["end_time"]), ("2030-12-12", "15:00", "17:00"))
        self.assertEqual(event["categories"], [{"id": Category.objects.get(name="Business").pk, "name": "Business"}])
        self.assertEqual((event["price"], event["price_label"]), (6.0, "$6.00"))
        self.assertEqual(event["submitter_email"], "host@example.org")
        self.assertEqual(Event.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_form_has_the_same_errors_as_submit(self):
        bad = form_payload(event_link="ftp://example.org", categories=[])
        checked = self.client.post(self.url, bad, content_type="application/json")
        submitted = self.client.post(reverse("event-list-create"), bad, content_type="application/json")
        self.assertEqual(checked.status_code, 400)
        self.assertEqual(checked.json(), submitted.json())

    @override_settings(EVENT_SUBMIT_RATE="1/hour")
    def test_checking_does_not_use_up_the_submit_limit(self):
        for _ in range(3):
            self.client.post(self.url, form_payload(), content_type="application/json")
        response = self.client.post(reverse("event-list-create"), form_payload(), content_type="application/json")
        self.assertEqual(response.status_code, 201)


@override_settings(**API_SETTINGS)
class CalendarFilterTests(TestCase):
    url = reverse("event-list-create")

    def titles(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200, response.content)
        return [e["title"] for e in response.json()]

    def test_upcoming_and_past(self):
        make_event(title="Old", start_at=timezone.now() - timedelta(days=3))
        make_event(title="Older", start_at=timezone.now() - timedelta(days=9))
        make_event(title="Soon", start_at=timezone.now() + timedelta(days=1))
        self.assertEqual(self.titles(when="upcoming"), ["Soon"])
        self.assertEqual(self.titles(when="past"), ["Old", "Older"])
        self.assertEqual(self.client.get(self.url, {"when": "someday"}).status_code, 400)

    def test_month_uses_new_york_days(self):
        # 10:30 PM on Dec 31 in New York is already Jan 1 in UTC.
        make_event(title="New Year's Eve", start_at=utc(2030, 1, 1, 3, 30))
        make_event(title="January", start_at=utc(2030, 1, 15, 15, 0))
        self.assertEqual(self.titles(month="2029-12"), ["New Year's Eve"])
        self.assertEqual(self.titles(month="2030-01"), ["January"])
        self.assertEqual(self.client.get(self.url, {"month": "Dec"}).status_code, 400)

    def test_one_new_york_day(self):
        make_event(title="Late", start_at=utc(2030, 1, 1, 3, 30))
        self.assertEqual(self.titles(date="2029-12-31"), ["Late"])
        self.assertEqual(self.titles(date="2030-01-01"), [])

    def test_category_filter_matches_any_listed_category(self):
        finance = Category.objects.get(name="Finance")
        marketing = Category.objects.get(name="Marketing")
        make_event(title="Cyber only")
        both = make_event(title="Finance too")
        both.categories.add(finance)
        make_event(title="Marketing too").categories.add(marketing)
        self.assertEqual(self.titles(category=str(finance.pk)), ["Finance too"])
        self.assertEqual(
            sorted(self.titles(category=f"{finance.pk},{marketing.pk}")), ["Finance too", "Marketing too"]
        )
        self.assertEqual(self.client.get(self.url, {"category": "finance"}).status_code, 400)

    def test_attendance_mode_filter(self):
        make_event(title="Online", attendance_mode="virtual")
        make_event(title="Library", attendance_mode="in_person")
        self.assertEqual(self.titles(attendance_mode="in_person"), ["Library"])
        self.assertEqual(self.client.get(self.url, {"attendance_mode": "hybrid"}).status_code, 400)

    def test_limit(self):
        for day in range(1, 4):
            make_event(start_at=timezone.now() + timedelta(days=day))
        self.assertEqual(len(self.titles(limit=2)), 2)


@override_settings(**API_SETTINGS)
class CalendarDaysTests(TestCase):
    url = reverse("event-days")

    def test_counts_events_per_new_york_day(self):
        make_event(start_at=utc(2030, 12, 12, 15, 0))
        make_event(start_at=utc(2030, 12, 12, 23, 0))
        make_event(start_at=utc(2031, 1, 1, 3, 0))  # Dec 31, 10 PM in New York
        make_event(start_at=utc(2030, 12, 20, 15, 0), status=Event.Status.REJECTED)
        body = self.client.get(self.url, {"month": "2030-12"}).json()
        self.assertEqual(body["month"], "2030-12")
        self.assertEqual(body["timezone"], "America/New_York")
        self.assertEqual(body["days"], [{"date": "2030-12-12", "count": 2}, {"date": "2030-12-31", "count": 1}])

    def test_a_multi_category_event_is_counted_once(self):
        event = make_event(start_at=utc(2030, 12, 12, 15, 0))
        event.categories.add(Category.objects.get(name="Finance"))
        body = self.client.get(self.url, {"month": "2030-12", "category": f"{event.categories.first().pk},{Category.objects.get(name='Finance').pk}"}).json()
        self.assertEqual(body["days"], [{"date": "2030-12-12", "count": 1}])

    def test_month_is_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)
        self.assertIn("month", response.json())


@override_settings(**API_SETTINGS)
class ManageLinkTurnedOffTests(TestCase):
    def test_manage_endpoints_answer_404_while_turned_off(self):
        event = make_event()
        headers = {"X-Manage-Key": str(event.manage_key)}
        for response in (
            self.client.get(reverse("manage-event"), headers=headers),
            self.client.patch(reverse("manage-event"), {}, content_type="application/json", headers=headers),
            self.client.post(reverse("manage-cancel"), headers=headers),
        ):
            self.assertEqual(response.status_code, 404)
            self.assertIn("turned off", response.json()["detail"])
        event.refresh_from_db()
        self.assertEqual(event.status, Event.Status.PENDING)


class OpenApiSpecTests(TestCase):
    """docs/openapi.yaml is the contract the frontend reads. It must match the code."""

    spec_path = Path(settings.BASE_DIR).parent / "docs" / "openapi.yaml"

    def test_schema_endpoint_and_docs_page_load(self):
        self.assertEqual(self.client.get(reverse("api-schema")).status_code, 200)
        self.assertEqual(self.client.get(reverse("api-docs")).status_code, 200)

    def test_committed_spec_matches_the_code(self):
        from io import StringIO

        out = StringIO()
        call_command("spectacular", "--validate", "--fail-on-warn", stdout=out)
        self.assertTrue(self.spec_path.exists(), "Run: python manage.py spectacular --file ../docs/openapi.yaml")
        self.assertEqual(
            out.getvalue().strip(),
            self.spec_path.read_text().strip(),
            "docs/openapi.yaml is out of date. Run: python manage.py spectacular --file ../docs/openapi.yaml",
        )
