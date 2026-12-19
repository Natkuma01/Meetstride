import { useEffect, useRef, useState } from 'react'
import { agree, RULES } from '../rules.js'

// "Before you continue": opens from View calendar, or when someone opens a
// protected link before agreeing. Agreeing continues to `next`.
function RulesDialog({ next, onClose }) {
  const dialog = useRef(null)
  const [checked, setChecked] = useState(false)

  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal()
  }, [])

  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="rules-title">
      <h2 id="rules-title">Before you continue</h2>
      <p>Agree to the five rules to open the calendar, view event details or submit an event.</p>
      <RulesList />
      <label className="check">
        <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
        I have read and agree to the community rules.
      </label>
      <p>
        <button
          type="button"
          disabled={!checked}
          onClick={() => {
            agree()
            window.location.assign(next)
          }}
        >
          Agree and continue
        </button>{' '}
        <button type="button" onClick={() => dialog.current.close()}>
          Back to landing
        </button>
      </p>
    </dialog>
  )
}

export function RulesList() {
  return (
    <ol>
      {RULES.map((rule) => (
        <li key={rule.title}>
          <strong>{rule.title}</strong> {rule.text}
        </li>
      ))}
    </ol>
  )
}

export default RulesDialog
