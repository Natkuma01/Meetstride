// Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { formatDate, formatTime, formatWhen, shiftMonth } from './format.js'

test('dates read as the same calendar day in any timezone', () => {
  for (const tz of ['America/Los_Angeles', 'America/New_York', 'Asia/Tokyo']) {
    process.env.TZ = tz
    assert.equal(formatDate('2026-12-12'), 'Sat, Dec 12, 2026')
  }
})

test('24-hour times become AM/PM', () => {
  assert.equal(formatTime('00:30'), '12:30 AM')
  assert.equal(formatTime('12:00'), '12:00 PM')
  assert.equal(formatTime('15:05'), '3:05 PM')
  assert.equal(formatTime(null), '')
})

test('event time line', () => {
  assert.equal(
    formatWhen({ date: '2026-12-12', start_time: '15:00', end_time: '17:00' }),
    'Sat, Dec 12, 2026 · 3:00 PM – 5:00 PM ET',
  )
  assert.equal(formatWhen({ date: '2026-12-12', start_time: '15:00', end_time: null }), 'Sat, Dec 12, 2026 · 3:00 PM ET')
})

test('months roll over the year', () => {
  assert.equal(shiftMonth('2026-12', 1), '2027-01')
  assert.equal(shiftMonth('2027-01', -1), '2026-12')
})
