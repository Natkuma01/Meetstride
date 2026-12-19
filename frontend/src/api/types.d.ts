// Friendly names for the generated API types. Import these in the real
// frontend; never edit schema.d.ts by hand (run `npm run gen:types`).
import type { components, operations } from './schema'

type Schemas = components['schemas']

/** An event on the calendar or the details page. */
export type Event = Schemas['Event']
/** The short landing-page card (no link, description or price). */
export type EventPreview = Schemas['EventPreview']
/** The submit response: an Event plus ref_number. */
export type EventCreated = Schemas['EventCreated']
/** What the Add Event form sends to validate and submit. */
export type EventInput = Schemas['EventCreateRequest']
/** The Review-step answer: { valid: true, event }. */
export type EventValidateResponse = Schemas['EventValidateResponse']
/** event inside EventValidateResponse: the event as it will be saved. */
export type EventReview = Schemas['EventReview']
export type Category = Schemas['Category']
export type CalendarDaysResponse = Schemas['CalendarDaysResponse']
export type EventStatus = Schemas['EventStatusEnum']
export type AttendanceMode = Schemas['AttendanceModeEnum']
/** Query parameters for GET /api/events/. */
export type EventListQuery = NonNullable<operations['events_list']['parameters']['query']>
/** A 400 body: each field (or query parameter) maps to its messages. */
export type FieldErrors = Record<string, string[]>
