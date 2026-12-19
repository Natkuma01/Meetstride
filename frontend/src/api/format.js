// Small display helpers shared by the placeholder pages. Pure functions, so
// they are easy to test and to reuse in the real frontend.

export const STATUS_LABELS = { pending: 'Pending review', approved: 'Approved' }
export const MODE_LABELS = { in_person: 'In person', virtual: 'Virtual' }

/** "2026-12-12" -> "Sat, Dec 12, 2026". The date is a New York calendar day. */
export function formatDate(isoDate) {
  const [year, month, day] = isoDate.split('-').map(Number)
  // Noon UTC keeps the same calendar day in every timezone.
  return new Date(Date.UTC(year, month - 1, day, 12)).toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

/** "15:00" -> "3:00 PM". */
export function formatTime(hhmm) {
  if (!hhmm) return ''
  const [hours, minutes] = hhmm.split(':').map(Number)
  const suffix = hours < 12 ? 'AM' : 'PM'
  return `${hours % 12 || 12}:${String(minutes).padStart(2, '0')} ${suffix}`
}

/** "Sat, Dec 12, 2026 · 3:00 PM – 5:00 PM ET" from an Event's New York fields. */
export function formatWhen({ date, start_time, end_time }) {
  const end = end_time ? ` – ${formatTime(end_time)}` : ''
  return `${formatDate(date)} · ${formatTime(start_time)}${end} ET`
}

/** "2026-12" for a Date, using its local calendar. */
export function monthKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
}

/** Moves a "YYYY-MM" key by whole months. */
export function shiftMonth(key, by) {
  const [year, month] = key.split('-').map(Number)
  return monthKey(new Date(year, month - 1 + by, 1))
}
