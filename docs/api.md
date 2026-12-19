# Meetstride API (v1.0)

Base path: `/api/`. Everything is JSON. There is no login and no CSRF token. In local development the Vite dev server forwards `/api` to Django, so call `/api/events/` from React with no host.

**The full contract is [`docs/openapi.yaml`](openapi.yaml).** It is built from the code, and a test fails if it falls out of date. While Django runs, browse it and try every call at http://127.0.0.1:8000/api/docs/. TypeScript types generated from it live in `frontend/src/api/`. For which screen calls what, see [frontend-integration.md](frontend-integration.md).

This page explains the rules the spec can't show.

## Endpoints at a glance

| Call | Used by | What it does |
| --- | --- | --- |
| `GET /api/categories/` | Form, calendar filter | The 8 categories. Load them; don't hard-code ids. |
| `GET /api/events/upcoming/?limit=5` | Landing page | Short entries for the next few **approved** events. Safe to show before the rules. |
| `GET /api/events/` | Calendar list | Pending and approved events, with filters (below). |
| `GET /api/events/days/?month=2026-12` | Calendar month picker | Which days have events, for the dots. |
| `GET /api/events/{id}/` | Event details | One event. `404` means show the unavailable-event state. |
| `POST /api/events/validate/` | Review step | Checks the form and returns the event as it will be saved. Saves nothing. |
| `POST /api/events/` | Submit event | Saves the event as Pending and sends the emails. |
| `GET /api/health/` | Testing | `{"status": "ok"}` |

`/api/manage/` and `/api/manage/cancel/` (the private edit link) are **off in v1.0** and answer `404`. See the end of this page.

## Times

People enter times in **New York time** (the form says "Start time (New York)"). The server converts to UTC for the database.

**Send** the form's values as they are:

| Field | Format | Example |
| --- | --- | --- |
| `date` | `YYYY-MM-DD` | `"2026-12-12"` |
| `start_time` | `HH:MM` 24-hour, or `h:MM AM/PM` | `"15:00"` or `"3:00 PM"` |
| `end_time` | same, optional, same day | `"17:00"`, or `null` |

`<input type="date">` and `<input type="time">` already produce these formats.

**Read** whichever suits the screen. Every event has both:

- `date`, `start_time`, `end_time` in New York time (`"2026-12-12"`, `"15:00"`, `"17:00"` or `null`) plus `"timezone": "America/New_York"`. Use these for the calendar, the review screen and labels like "3:00 PM ET".
- `start_at`, `end_at` in UTC (`"2026-12-12T20:00:00Z"`). Use these if you want to show the viewer's own local time.

Rules: the start must be in the future, and the end time must be after the start time on the same day.

Scripts can send `start_at` / `end_at` (ISO 8601 with an offset) instead of `date` / `start_time` / `end_time`. Sending both styles at once is a `400`.

## Price

`price` is US dollars. `0` means free, and that's the default.

- **Send** nothing, `null` or `0` for a free event. Send `6`, `"6"` or `"6.00"` for a paid one. Up to `9999.99`, 2 decimals at most.
- **Read** `price` as a number (`0`, `6.0`) and `price_label` as ready-to-show text: `"Free"`, `"$6.00"` or `"$1,250.50"`. Just display `price_label`.

The placeholder form has a "Free" checkbox, ticked by default. Unticking shows a dollar box.

## The event object

```json
{
  "id": 7,
  "title": "Portfolio Feedback Exchange",
  "status": "pending",
  "start_at": "2026-12-12T20:00:00Z",
  "end_at": null,
  "date": "2026-12-12",
  "start_time": "15:00",
  "end_time": null,
  "timezone": "America/New_York",
  "attendance_mode": "in_person",
  "price": 0,
  "price_label": "Free",
  "event_link": "https://example.org/portfolio",
  "description": "Bring one portfolio project.",
  "categories": [{ "id": 5, "name": "Business" }],
  "submitter_name": "Anonymous"
}
```

- `status` is `pending` or `approved`. Show pending events with a lighter look **and** a "Pending review" text label, so the meaning doesn't rely on color.
- `attendance_mode` is `in_person` or `virtual`.
- `event_link` is the "Where to find the event?" link (the organizer's page).
- `submitter_name` is optional and the v1.0 form doesn't ask for it, so it's usually `"Anonymous"`.
- The submitter's email, the reference number and the private key are never in public responses.

## `GET /api/events/` filters

All optional, and they combine.

| Parameter | Meaning |
| --- | --- |
| `when` | `upcoming` (not ended yet, soonest first) or `past` (already ended, most recent first). |
| `month` | A New York month, like `2026-12`. |
| `date` | One New York day, like `2026-12-12`. This is what "View event date" uses. |
| `category` | Category ids, comma separated: `3` or `1,3`. Matches events in any of them. |
| `attendance_mode` | `in_person` or `virtual`. |
| `limit` | 1 to 100. |
| `start`, `end` | Older UTC range filters on the start time. Prefer `month` or `date`. |

A bad value is a `400` naming the parameter, like `{"month": ["Use a month like 2026-12."]}`.

## `GET /api/events/days/?month=2026-12`

Takes `month` (required), plus `category` and `attendance_mode`.

```json
{
  "month": "2026-12",
  "timezone": "America/New_York",
  "days": [{ "date": "2026-12-12", "count": 2 }, { "date": "2026-12-31", "count": 1 }]
}
```

## `POST /api/events/validate/` (Review step)

Send exactly what you'd send to submit. It runs every check submit runs, but saves nothing and sends no email. It isn't rate limited.

- `200` returns `{"valid": true, "event": {...}}`. `event` holds the values as they'll be saved: title, New York date and times, UTC instants, attendance mode, `price` and `price_label`, link, description, email, and categories **with names**. Fill the review screen from it.
- `400` has the same field errors submit would give.

## `POST /api/events/` (Submit event)

| Field | Required | Notes |
| --- | --- | --- |
| `title` | yes | Up to 200 characters. |
| `categories` | yes | A list of category ids. At least one. |
| `attendance_mode` | yes | `in_person` or `virtual`. |
| `date` | yes | New York date. |
| `start_time` | yes | New York time. |
| `end_time` | no | Must be after `start_time`. |
| `event_link` | yes | "Where to find the event?" Must start with `http://` or `https://`. Up to 500 characters. |
| `submitter_email` | yes | Never shown publicly. Used for the receipt and approval emails. |
| `price` | no | See Price. Free when left out. |
| `description` | no | |
| `submitter_name` | no | Not on the v1.0 form. |
| `fax_number` | yes, as `""` | The spam trap. See below. |

Any `status` sent in the body is ignored. New events are always Pending.

Success is `201` with the saved event plus `ref_number`, like `MS-A3F19C2B`. Show it on the confirmation screen so the person can quote it in an email. The number is random on purpose, so nobody can guess other events' numbers. Events saved before v1.0 keep their older `SW-` numbers.

The submit `201` means the event **was saved**. Emails are sent after saving, and a failed email never turns a save into an error. So don't promise on screen that an email arrived.

### Errors

Bad input is `400`. The body maps each field to a list of messages. Show each message next to its field.

```json
{
  "start_time": ["The event start must be in the future."],
  "categories": ["Choose at least one category."]
}
```

A missing required field says `"This field is required."`, and an empty form lists every missing field at once (including `date` and `start_time`). Every other error is `{"detail": "..."}`.

| Status | Show |
| --- | --- |
| `400` | Each message under its field. Keep what they typed. |
| `404` | The unavailable-event state (event details), or "This page is not available." |
| `429` | "Too many submissions. Please try again later." The `Retry-After` header says how many seconds. |
| `0` / network error | "We could not reach the server." with a retry button. Keep what they typed. |

### Spam protection (add this to the form)

The form needs a hidden trap field called `fax_number`. Real people never see it, so it stays empty. Bots fill in every box they find.

- Add an input named `fax_number` and hide it with CSS (`position: absolute; left: -9999px`) plus `tabIndex={-1}`, `autoComplete="off"` and `aria-hidden="true"`. Don't use `type="hidden"` or `display: none`, because some bots skip those.
- Send it with the rest of the body as `""`.
- If it has any value, the API replies `201` as if it worked, but saves nothing and sends no email. The fake reply has only `status` and `ref_number`.

There is also a rate limit: **25 submits per hour for each visitor address** (`EVENT_SUBMIT_RATE` in `.env`). Reading the calendar and the validate step are never limited.

## Emails

On submit the backend sends two emails from `meetstride@gmail.com`: a receipt to the submitter (with the reference number) and a heads-up to the project inbox. When the admin approves, the submitter gets a third email. Rejecting sends nothing. Event times in emails are New York time.

Events that stay Pending for more than 24 hours get one reminder email to the project inbox (`python manage.py send_pending_reminders`, run hourly by cron).

## Changes and cancellations (v1.0)

In v1.0 submitters can't edit or delete their events. The receipt email asks them to email the project inbox with their reference number, and the admin changes, cancels or deletes the event in Django admin.

The older private edit link (SSP-20) is still in the code but turned off with `MANAGE_LINK_ENABLED=False`. While it's off, `GET/PATCH /api/manage/` and `POST /api/manage/cancel/` answer `404` with a `detail` message, and the receipt email has no link. Set `MANAGE_LINK_ENABLED=True` in `.env` to bring it back. Its contract is in `openapi.yaml` under the "manage (off in v1.0)" tag.
