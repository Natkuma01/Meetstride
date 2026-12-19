# Frontend integration guide

For whoever builds the real Meetstride frontend from the Figma design. The backend is done for v1.0, and `frontend/` holds a plain placeholder UI that proves every call works. Replace its pages with the real design, one at a time.

## What to reuse and what to throw away

| Path | Keep? | What it is |
| --- | --- | --- |
| `docs/openapi.yaml` | Keep | The API contract, generated from Django. The source of truth. |
| `frontend/src/api/schema.d.ts` | Keep (generated) | TypeScript types from the spec. Never edit by hand. Run `npm run gen:types` after the API changes. |
| `frontend/src/api/types.d.ts` | Keep | Friendly names: `Event`, `EventPreview`, `EventInput`, `EventCreated`, `EventReview`, `Category`, `CalendarDaysResponse`, `FieldErrors`. |
| `frontend/src/api/client.js` | Keep | One function per endpoint. Never throws. Returns `{ ok, status, data, fieldErrors }`. |
| `frontend/src/api/format.js` | Keep if useful | Date, time and label helpers, with tests. |
| `frontend/src/rules.js` | Keep | The 5 rules text, and the "agreed" flag in `localStorage`. |
| `frontend/src/pages/*`, `App.jsx`, `App.css` | Replace | Placeholder screens. |

The client works from plain JavaScript (JSDoc types) and from TypeScript. If you move to TypeScript, import types from `src/api/types`.

## Screen by screen

| Screen (Figma) | Call | Notes |
| --- | --- | --- |
| Landing, "Upcoming events" | `listUpcoming(5)` | A list of approved events only: title, date, time, format, categories. Full details stay behind the rules. |
| Landing, "View calendar" | none | If `hasAgreed()`, go to the calendar. Otherwise open "Before you continue". |
| Before you continue (rules dialog) | none | Unchecked checkbox, "Agree and continue" (calls `agree()` then goes on), "Back to landing" (records nothing). |
| Calendar, category chips | `listCategories()` | 8 categories. Pass the chosen ids as `category`. |
| Calendar, Upcoming / Past | `listEvents({ when: 'upcoming' })` | `when: 'past'` comes back most recent first. |
| Calendar, month picker dots | `getCalendarDays('2026-12', filters)` | `days: [{ date, count }]` in New York days. |
| Calendar, click a day / "View event date" | `listEvents({ date: '2026-12-12' })` | |
| Event details | `getEvent(id)` | `404` means show the unavailable-event state. |
| Create an event, step 1 | `listCategories()` | Fields below. |
| Step 1 "Review details" | `validateEvent(input)` | `200`: show step 2 from `data.event`. `400`: show `fieldErrors` next to each field. |
| Step 2 "Submit event" | `createEvent(input)` | Disable the button while sending. `201`: show step 3. Otherwise keep the values and offer retry. |
| Step 3 confirmation | none | `ref_number`, "Pending review", "View your event" (`/events/{id}`), "View event date" (`date`). |

The rules gate covers the calendar, event details and the form, including direct links. After agreeing, continue to the page they asked for. The placeholder `App.jsx` shows one way to do it.

## Add Event form to API fields

| Form label | Field | Input |
| --- | --- | --- |
| Event title * | `title` | text |
| Categories * | `categories` | array of ids, at least one |
| Virtual or in person * | `attendance_mode` | `"virtual"` or `"in_person"` |
| Date * | `date` | `"2026-12-12"` (`<input type="date">`) |
| Start time (New York) * | `start_time` | `"15:00"` or `"3:00 PM"` |
| End time (New York, optional) | `end_time` | same, or `null` |
| Price (Free by default) | `price` | leave out / `0` for free, or `"6.00"` |
| Description | `description` | text |
| Where to find the event? * | `event_link` | `https://…` |
| Your email * | `submitter_email` | email |
| (hidden spam trap) | `fax_number` | always `""`. Must be an off-screen input, not `type="hidden"`. See api.md. |

Leave empty boxes out of the body, so the API answers "This field is required." for them. `toInput()` in `pages/CreateEventPage.jsx` does this.

## Showing things

- **Times:** show `date`, `start_time` and `end_time` with "ET", like the prototype. `formatWhen(event)` gives "Sat, Dec 12, 2026 · 3:00 PM – 5:00 PM ET". If you'd rather show the viewer's own time, use `start_at` / `end_at` (UTC).
- **Status:** `pending` gets a lighter look plus a "Pending review" label. `approved` gets an "Approved" label. Never rely on color alone.
- **Price:** show `price_label` ("Free" or "$6.00").
- **Format:** `in_person` is "In person", `virtual` is "Virtual" (`MODE_LABELS`).

## Errors

| `status` | Meaning | Show |
| --- | --- | --- |
| `0` | Network down or server unreachable | A retry button. Keep their input. |
| `400` | Bad input | `fieldErrors[field]` under each field. |
| `404` | Event not available | The unavailable-event state. |
| `429` | Too many submissions | "Too many submissions. Please try again later." |
| other | Server problem | `data.detail`, or a generic message. |

`errorMessage(result)` in `client.js` turns any failed result into one plain sentence.

## Running it

```bash
# Terminal 1 (from backend/, with the venv active)
python manage.py runserver

# Terminal 2
cd frontend
npm install
npm run dev        # http://localhost:5173, /api is forwarded to Django
npm test           # helper tests
npm run gen:types  # after any API change: refresh src/api/schema.d.ts
```

Live API docs, where you can try every call: http://127.0.0.1:8000/api/docs/

If the frontend is ever served from a different host than the API, build it with `VITE_API_BASE_URL=https://api.example.com` and add that site to `CORS_ALLOWED_ORIGINS` in the backend `.env`.

## When the API changes

1. Change the Django code.
2. `python manage.py spectacular --file ../docs/openapi.yaml` (from `backend/`). The test suite fails until you do.
3. `npm run gen:types` (from `frontend/`).
4. Update `docs/api.md` if a rule changed.
