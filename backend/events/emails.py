"""Emails the site sends.

Every function here swallows send errors and logs them. A broken mail server
must never stop an event from being saved or approved. The cost is that a
failed email is only visible in the server log, so check it during testing.
"""

import logging

from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import EVENT_TIMEZONE

logger = logging.getLogger(__name__)


def when(value):
    """Event times in emails use New York time, like the site."""
    return f"{timezone.localtime(value, ZoneInfo(EVENT_TIMEZONE)):%a %b %d, %Y %I:%M %p} ET"


def manage_link(event):
    # The key sits after the # on purpose. Browsers never send that part to a
    # server, so it stays out of server logs. The React page reads it from
    # window.location.hash and sends it to the API in the X-Manage-Key header.
    return f"{settings.FRONTEND_BASE_URL}/events/manage#{event.manage_key}"


def _send(subject, message, recipient):
    if not recipient:
        logger.warning("Email %r skipped: no recipient configured.", subject)
        return False
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [recipient],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Could not send email %r to %s", subject, recipient)
        return False
    return True


def send_receipt_email(event):
    """To the submitter, right after they submit."""
    if settings.MANAGE_LINK_ENABLED:
        changes = (
            "Need to fix a detail or cancel? Use your private link:\n"
            f"{manage_link(event)}\n\n"
            "Keep this email. Anyone with that link can change your event, "
            "so please do not forward it."
        )
    else:
        changes = (
            "Need to fix a detail or cancel? Email "
            f"{settings.ADMIN_NOTIFICATION_EMAIL} with your reference number "
            "and we'll take care of it."
        )
    message = (
        f"Thank you for sharing \"{event.title}\" with Meetstride.\n\n"
        f"Starts: {when(event.start_at)}\n\n"
        "Your event is waiting for review. Until it's reviewed it shows on the "
        "calendar as Pending review. Review does not guarantee approval.\n\n"
        f"Reference number: {event.ref_number}\n\n"
        f"{changes}"
    )
    return _send(
        f"We got your event: {event.title} ({event.ref_number})",
        message,
        event.submitter_email,
    )


def send_admin_new_event_email(event):
    """To the project inbox, so someone knows an event is waiting."""
    message = (
        "A new event is waiting for review.\n\n"
        f"Title: {event.title}\n"
        f"Reference number: {event.ref_number}\n"
        f"Starts: {when(event.start_at)}\n"
        f"Submitted by: {event.submitter_email}\n\n"
        "Review it in Django admin: set its status to Approved or Rejected."
    )
    return _send(
        f"New event to review: {event.title} ({event.ref_number})",
        message,
        settings.ADMIN_NOTIFICATION_EMAIL,
    )


def send_admin_event_edited_email(event):
    """To the project inbox, when an approved event was edited and is back in Pending."""
    message = (
        "An approved event was edited, so it is back in Pending.\n\n"
        f"Title: {event.title}\n"
        f"Reference number: {event.ref_number}\n"
        f"Starts: {when(event.start_at)}\n\n"
        "Review it in Django admin: set its status to Approved again."
    )
    return _send(
        f"Edited event needs review: {event.title} ({event.ref_number})",
        message,
        settings.ADMIN_NOTIFICATION_EMAIL,
    )


def send_pending_reminder_email(events, hours):
    """To the project inbox: one email listing every event waiting too long."""
    lines = [
        f"- {e.title} ({e.ref_number}), starts {when(e.start_at)}"
        for e in events
    ]
    count = len(lines)
    noun = "event is" if count == 1 else "events are"
    message = (
        f"{count} {noun} still waiting for review after {hours} hours:\n\n"
        + "\n".join(lines)
        + "\n\nReview them in Django admin: set each status to Approved or Rejected."
    )
    return _send(
        f"Reminder: {count} {'event' if count == 1 else 'events'} waiting for review",
        message,
        settings.ADMIN_NOTIFICATION_EMAIL,
    )


def send_submission_emails(event):
    send_receipt_email(event)
    send_admin_new_event_email(event)


def send_approval_email(event):
    """To the submitter, when the admin approves. Rejecting sends nothing."""
    message = (
        f"Good news. \"{event.title}\" is approved and now shows clearly "
        "on the Meetstride calendar.\n\n"
        f"Reference number: {event.ref_number}"
    )
    return _send(
        f"Your event is live: {event.title}",
        message,
        event.submitter_email,
    )
