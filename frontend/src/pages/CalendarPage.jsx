import { useEffect, useState } from 'react'
import { errorMessage, getCalendarDays, listEvents } from '../api/client.js'
import { formatDate, formatWhen, MODE_LABELS, monthKey, shiftMonth, STATUS_LABELS } from '../api/format.js'

// Placeholder layout: filters, a month of days with events, and the list.
// Filters live in the URL (?when=, ?date=, ?category=, ?mode=) so links like
// "View event date" work.
function CalendarPage({ categories }) {
  const params = new URLSearchParams(window.location.search)
  const date = params.get('date') ?? ''
  const [when, setWhen] = useState(params.get('when') ?? (date ? '' : 'upcoming'))
  const [category, setCategory] = useState(params.get('category') ?? '')
  const [mode, setMode] = useState(params.get('mode') ?? '')
  const [month, setMonth] = useState(date ? date.slice(0, 7) : monthKey(new Date()))
  const [days, setDays] = useState([])
  const [result, setResult] = useState(null)

  const filters = { category, attendance_mode: mode }

  useEffect(() => {
    setResult(null)
    listEvents({ ...filters, when: when || undefined, date: date || undefined }).then(setResult)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [when, category, mode, date])

  useEffect(() => {
    getCalendarDays(month, filters).then((r) => setDays(r.ok ? r.data.days : []))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [month, category, mode])

  return (
    <>
      <p>
        <a href="/events/new">Create an event</a> · <a href="/rules">Community rules</a> · <a href="/">Home</a>
      </p>

      <fieldset>
        <legend>Filters</legend>
        <label>
          Category{' '}
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Virtual or in person{' '}
          <select value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="">Both</option>
            <option value="virtual">Virtual</option>
            <option value="in_person">In person</option>
          </select>
        </label>
        {!date && (
          <p>
            <button type="button" disabled={when === 'upcoming'} onClick={() => setWhen('upcoming')}>
              Upcoming
            </button>{' '}
            <button type="button" disabled={when === 'past'} onClick={() => setWhen('past')}>
              Past
            </button>
          </p>
        )}
      </fieldset>

      <section>
        <h2>
          <button type="button" onClick={() => setMonth(shiftMonth(month, -1))}>‹</button> {month}{' '}
          <button type="button" onClick={() => setMonth(shiftMonth(month, 1))}>›</button>
        </h2>
        {days.length === 0 ? (
          <p>No events this month.</p>
        ) : (
          <p>
            Days with events:{' '}
            {days.map((d) => (
              <a key={d.date} href={`/calendar?date=${d.date}`} style={{ marginRight: '0.75rem' }}>
                {d.date.slice(8)} ({d.count})
              </a>
            ))}
          </p>
        )}
      </section>

      <section>
        <h2>{date ? `Events on ${formatDate(date)}` : when === 'past' ? 'Past events' : 'Upcoming events'}</h2>
        {date && <a href="/calendar">Show all upcoming</a>}
        <p className="muted">All times are New York time (ET).</p>
        {result === null && <p>Loading…</p>}
        {result && !result.ok && <p className="error">{errorMessage(result)}</p>}
        {result?.ok && result.data.length === 0 && <p>No events match.</p>}
        <ul>
          {result?.ok &&
            result.data.map((event) => (
              <li key={event.id} className={event.status}>
                {formatWhen(event)} · <a href={`/events/${event.id}`}>{event.title}</a> ·{' '}
                <span className="badge">{STATUS_LABELS[event.status]}</span>
                <br />
                {event.categories.map((c) => c.name).join(', ')} · {MODE_LABELS[event.attendance_mode]} ·{' '}
                {event.price_label}
              </li>
            ))}
        </ul>
      </section>
    </>
  )
}

export default CalendarPage
