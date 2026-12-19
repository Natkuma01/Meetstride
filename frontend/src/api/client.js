// The Meetstride API client. One function per endpoint.
//
// This file and ./types.d.ts are the integration point for the real frontend:
// pages only talk to the backend through these functions. The request and
// response shapes come from docs/openapi.yaml (also live at /api/docs/ while
// Django runs). After the API changes, regenerate the types with:
//
//   npm run gen:types
//
// Every function resolves to a Result and never throws:
//   { ok: true,  status, data }               success
//   { ok: false, status, data, fieldErrors }  failure
// status is 0 when the server could not be reached. fieldErrors is the
// { field: [messages] } map on a 400, otherwise {}. data.detail holds the
// message for other errors.

/** @typedef {import('./types').Event} Event */
/** @typedef {import('./types').EventPreview} EventPreview */
/** @typedef {import('./types').EventCreated} EventCreated */
/** @typedef {import('./types').EventInput} EventInput */
/** @typedef {import('./types').EventValidateResponse} EventValidateResponse */
/** @typedef {import('./types').Category} Category */
/** @typedef {import('./types').CalendarDaysResponse} CalendarDaysResponse */
/** @typedef {import('./types').EventListQuery} EventListQuery */
/**
 * @template T
 * @typedef {{ ok: true, status: number, data: T, fieldErrors: {} } |
 *           { ok: false, status: number, data: any, fieldErrors: Record<string, string[]> }} Result
 */

// Same origin in development (the Vite proxy forwards /api to Django). Set
// VITE_API_BASE_URL at build time if the API lives on another host.
const BASE = (import.meta.env?.VITE_API_BASE_URL ?? '').replace(/\/$/, '') + '/api/'

async function request(path, { method = 'GET', query, body } = {}) {
  const url = new URL(BASE + path, window.location.origin)
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === '') continue
    url.searchParams.set(key, Array.isArray(value) ? value.join(',') : String(value))
  }

  let response
  try {
    response = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    return { ok: false, status: 0, data: null, fieldErrors: {} }
  }
  const data = await response.json().catch(() => null)
  const fieldErrors = response.status === 400 && data && !data.detail ? data : {}
  return { ok: response.ok, status: response.status, data, fieldErrors }
}

/** @returns {Promise<Result<{status: string}>>} */
export const getHealth = () => request('health/')

/** Categories for the form and the calendar filter. @returns {Promise<Result<Category[]>>} */
export const listCategories = () => request('categories/')

/**
 * Calendar events. Pending and approved only.
 * @param {EventListQuery} [query] e.g. { when: 'upcoming', month: '2026-12', category: [1, 3] }
 * @returns {Promise<Result<Event[]>>}
 */
export const listEvents = (query) => request('events/', { query })

/**
 * Short cards for the landing page (safe to show before the rules).
 * @param {number} [limit] default 5
 * @returns {Promise<Result<EventPreview[]>>}
 */
export const listUpcoming = (limit) => request('events/upcoming/', { query: { limit } })

/** One event. 404 means show the unavailable-event state. @returns {Promise<Result<Event>>} */
export const getEvent = (id) => request(`events/${id}/`)

/**
 * Which days in a month have events (dots on the month picker).
 * @param {string} month 'YYYY-MM'
 * @param {{category?: number[], attendance_mode?: string}} [filters]
 * @returns {Promise<Result<CalendarDaysResponse>>}
 */
export const getCalendarDays = (month, filters) =>
  request('events/days/', { query: { month, ...filters } })

/**
 * The Review step. Checks the form without saving anything.
 * @param {EventInput} input
 * @returns {Promise<Result<EventValidateResponse>>}
 */
export const validateEvent = (input) => request('events/validate/', { method: 'POST', body: input })

/**
 * Submit. Always include fax_number: '' from the hidden spam-trap input.
 * A 429 means too many submissions from this visitor; ask them to try later.
 * @param {EventInput} input
 * @returns {Promise<Result<EventCreated>>}
 */
export const createEvent = (input) => request('events/', { method: 'POST', body: input })

/** A plain-English message for a failed Result, for a banner. */
export function errorMessage(result) {
  if (result.status === 0) return 'We could not reach the server. Check your connection and try again.'
  if (result.status === 400) return 'Please fix the highlighted fields.'
  if (result.status === 404) return result.data?.detail ?? 'This page is not available.'
  if (result.status === 429) return 'Too many submissions. Please try again later.'
  return result.data?.detail ?? 'Something went wrong. Please try again.'
}
