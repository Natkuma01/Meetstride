import { useState } from 'react'
import { createEvent, errorMessage, validateEvent } from '../api/client.js'
import { formatWhen, MODE_LABELS } from '../api/format.js'

// Three steps, like the prototype: Event details -> Review -> Confirmation.
// The Review step is filled from the server's validate answer, so what the
// person checks is exactly what will be saved.

const EMPTY = {
  title: '',
  categories: [],
  attendance_mode: '',
  date: '',
  start_time: '',
  end_time: '',
  description: '',
  event_link: '',
  submitter_email: '',
  is_free: true,
  price: '',
}

/** Form state -> API body. Empty boxes are left out so the API says "required". */
export function toInput(values, faxNumber) {
  const body = { fax_number: faxNumber }
  for (const [key, value] of Object.entries(values)) {
    if (key === 'is_free' || key === 'price') continue
    if (value === '' || (Array.isArray(value) && value.length === 0)) continue
    body[key] = value
  }
  body.end_time = values.end_time || null
  body.price = values.is_free ? 0 : values.price === '' ? undefined : values.price
  return body
}

function CreateEventPage({ categories }) {
  const [values, setValues] = useState(EMPTY)
  const [faxNumber, setFaxNumber] = useState('')
  const [step, setStep] = useState('form') // form | review | done
  const [errors, setErrors] = useState({})
  const [banner, setBanner] = useState('')
  const [busy, setBusy] = useState(false)
  const [review, setReview] = useState(null)
  const [created, setCreated] = useState(null)

  const set = (name, value) => setValues((v) => ({ ...v, [name]: value }))
  const toggleCategory = (id) =>
    set('categories', values.categories.includes(id) ? values.categories.filter((c) => c !== id) : [...values.categories, id])

  const check = async (e) => {
    e.preventDefault()
    setBusy(true)
    setBanner('')
    const result = await validateEvent(toInput(values, faxNumber))
    setBusy(false)
    setErrors(result.fieldErrors)
    if (result.ok) {
      setReview(result.data.event)
      setStep('review')
    } else {
      setBanner(errorMessage(result))
    }
  }

  const submit = async () => {
    setBusy(true)
    setBanner('')
    const result = await createEvent(toInput(values, faxNumber))
    setBusy(false)
    if (result.ok) {
      setCreated(result.data)
      setStep('done')
    } else {
      // Keep everything they typed. A 400 here sends them back to fix it.
      setErrors(result.fieldErrors)
      if (result.status === 400) setStep('form')
      setBanner(errorMessage(result))
    }
  }

  if (step === 'done') {
    return (
      <section>
        <p>Step 3 of 3 · Confirmation</p>
        <h2>Event submitted</h2>
        <p>
          <span className="badge">Pending review</span>
        </p>
        <p>
          Reference number: <strong>{created.ref_number}</strong>
          <br />
          Keep this number if you need to ask about your listing.
        </p>
        <p>
          {created.id ? <a href={`/events/${created.id}`}>View your event</a> : null}{' '}
          {created.date ? <a href={`/calendar?date=${created.date}`}>View event date</a> : <a href="/calendar">Back to calendar</a>}
        </p>
      </section>
    )
  }

  if (step === 'review') {
    return (
      <section>
        <p>Step 2 of 3 · Review</p>
        <h2>Check your details</h2>
        <dl>
          <dt>Event title</dt>
          <dd>{review.title}</dd>
          <dt>Categories and format</dt>
          <dd>
            {review.categories.map((c) => c.name).join(', ')} · {MODE_LABELS[review.attendance_mode]}
          </dd>
          <dt>Date and time</dt>
          <dd>{formatWhen(review)}</dd>
          <dt>Price</dt>
          <dd>{review.price_label}</dd>
          <dt>Description</dt>
          <dd>{review.description || '—'}</dd>
          <dt>Where to find the event?</dt>
          <dd>{review.event_link}</dd>
          <dt>Your email (private)</dt>
          <dd>{review.submitter_email}</dd>
        </dl>
        <p>After you submit, your event appears in the calendar as Pending review.</p>
        <button type="button" onClick={() => setStep('form')} disabled={busy}>
          Edit details
        </button>{' '}
        <button type="button" onClick={submit} disabled={busy}>
          {busy ? 'Submitting…' : 'Submit event'}
        </button>
        {banner && (
          <p className="error">
            {banner}{' '}
            <button type="button" onClick={submit} disabled={busy}>
              Try again
            </button>
          </p>
        )}
      </section>
    )
  }

  const err = (name) => errors[name] && <span className="error">{[].concat(errors[name]).join(' ')}</span>

  return (
    <form onSubmit={check} noValidate>
      <p>
        <a href="/calendar">Back to calendar</a>
      </p>
      <p>Step 1 of 3 · Event details</p>
      <h2>Create an event</h2>
      <p className="muted">Fields marked * are required.</p>

      <label>
        Event title *
        <input value={values.title} onChange={(e) => set('title', e.target.value)} />
        {err('title')}
      </label>

      <fieldset>
        <legend>Categories * (choose at least one)</legend>
        {categories.map((c) => (
          <label key={c.id} className="check">
            <input type="checkbox" checked={values.categories.includes(c.id)} onChange={() => toggleCategory(c.id)} />
            {c.name}
          </label>
        ))}
        {err('categories')}
      </fieldset>

      <label>
        Virtual or in person *
        <select value={values.attendance_mode} onChange={(e) => set('attendance_mode', e.target.value)}>
          <option value="">Select virtual or in person</option>
          <option value="virtual">Virtual</option>
          <option value="in_person">In person</option>
        </select>
        {err('attendance_mode')}
      </label>

      <label>
        Date *
        <input type="date" value={values.date} onChange={(e) => set('date', e.target.value)} />
        {err('date')}
      </label>
      <label>
        Start time (New York) *
        <input type="time" value={values.start_time} onChange={(e) => set('start_time', e.target.value)} />
        {err('start_time')}
      </label>
      <label>
        End time (New York, optional)
        <input type="time" value={values.end_time} onChange={(e) => set('end_time', e.target.value)} />
        {err('end_time')}
      </label>

      <fieldset>
        <legend>Price</legend>
        <label className="check">
          <input type="checkbox" checked={values.is_free} onChange={(e) => set('is_free', e.target.checked)} />
          Free
        </label>
        {!values.is_free && (
          <label>
            Price in US dollars
            <input inputMode="decimal" placeholder="6.00" value={values.price} onChange={(e) => set('price', e.target.value)} />
          </label>
        )}
        {err('price')}
      </fieldset>

      <label>
        Description
        <textarea rows="3" value={values.description} onChange={(e) => set('description', e.target.value)} />
        {err('description')}
      </label>

      <label>
        Where to find the event? *
        <input type="url" placeholder="https://" value={values.event_link} onChange={(e) => set('event_link', e.target.value)} />
        <small>Paste a link to the organizer&apos;s event page.</small>
        {err('event_link')}
      </label>

      <label>
        Your email *
        <input type="email" value={values.submitter_email} onChange={(e) => set('submitter_email', e.target.value)} />
        <small>Used for updates about this submission. Your email stays private.</small>
        {err('submitter_email')}
      </label>

      {/* Spam trap: people never see it, bots fill it in. Keep it like this. */}
      <input
        className="trap"
        name="fax_number"
        aria-hidden="true"
        tabIndex={-1}
        autoComplete="off"
        value={faxNumber}
        onChange={(e) => setFaxNumber(e.target.value)}
      />

      <button type="submit" disabled={busy}>
        {busy ? 'Checking…' : 'Review details'}
      </button>{' '}
      <a href="/calendar">Cancel</a>
      {banner && <p className="error">{banner}</p>}
    </form>
  )
}

export default CreateEventPage
