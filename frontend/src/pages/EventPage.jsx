import { useEffect, useState } from 'react'
import { errorMessage, getEvent } from '../api/client.js'
import { formatWhen, MODE_LABELS, STATUS_LABELS } from '../api/format.js'

function EventPage({ id }) {
  const [result, setResult] = useState(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    getEvent(id).then(setResult)
  }, [id])

  if (result === null) return <p>Loading…</p>
  if (result.status === 404) {
    return (
      <>
        <h2>This event is not available</h2>
        <p>It may have been removed, or the link is wrong.</p>
        <a href="/calendar">Back to calendar</a>
      </>
    )
  }
  if (!result.ok) return <p className="error">{errorMessage(result)}</p>

  const event = result.data
  return (
    <article>
      <p>{event.categories.map((c) => c.name).join(', ')}</p>
      <h2>{event.title}</h2>
      <p>
        <span className="badge">{STATUS_LABELS[event.status]}</span>
      </p>
      <p>
        {formatWhen(event)}
        <br />
        {MODE_LABELS[event.attendance_mode]} · {event.price_label}
      </p>
      {event.description && <p>{event.description}</p>}
      {event.status === 'pending' && (
        <p className="muted">
          An administrator will review this listing. For event details and participation requirements, use the
          organizer&apos;s page.
        </p>
      )}
      <p>
        Where to find the event?{' '}
        <a href={event.event_link} target="_blank" rel="noreferrer">
          {event.event_link}
        </a>
      </p>
      <p>
        <a href={`/calendar?date=${event.date}`}>Back to event date</a>{' '}
        <button
          type="button"
          onClick={() => navigator.clipboard?.writeText(window.location.href).then(() => setCopied(true))}
        >
          {copied ? 'Link copied' : 'Share event'}
        </button>
      </p>
    </article>
  )
}

export default EventPage
