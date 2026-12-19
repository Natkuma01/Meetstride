import { useEffect, useState } from 'react'
import { listUpcoming } from '../api/client.js'
import { formatWhen, STATUS_LABELS } from '../api/format.js'
import { hasAgreed } from '../rules.js'
import RulesDialog, { RulesList } from './RulesDialog.jsx'

// Placeholder layout. The real design is in Figma; this only proves the API.
function LandingPage({ gateFor, showRules }) {
  const [upcoming, setUpcoming] = useState(null)
  // Someone opened a protected link without agreeing: ask, then send them on.
  const [rulesNext, setRulesNext] = useState(gateFor ?? null)

  useEffect(() => {
    listUpcoming(5).then((result) => setUpcoming(result.ok ? result.data : []))
  }, [])

  const openCalendar = () => (hasAgreed() ? window.location.assign('/calendar') : setRulesNext('/calendar'))

  return (
    <>
      <section>
        <h1>Meetstride</h1>
        <p>Find your next career event in NYC. No account needed.</p>
        <button type="button" onClick={openCalendar}>
          View calendar
        </button>
      </section>

      <section>
        <h2>Upcoming events</h2>
        {upcoming === null && <p>Loading…</p>}
        {upcoming?.length === 0 && <p>No upcoming events yet.</p>}
        <ul>
          {upcoming?.map((event) => (
            <li key={event.id}>
              {formatWhen(event)} · <strong>{event.title}</strong> ·{' '}
              {event.categories.map((c) => c.name).join(', ')} · {STATUS_LABELS[event.status]}
            </li>
          ))}
        </ul>
        <p>Agree to the community rules to see full event details.</p>
      </section>

      {showRules && (
        <section>
          <h2>Community rules</h2>
          <RulesList />
        </section>
      )}

      {rulesNext && <RulesDialog next={rulesNext} onClose={() => setRulesNext(null)} />}
    </>
  )
}

export default LandingPage
