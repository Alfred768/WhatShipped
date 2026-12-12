import test from 'node:test'
import assert from 'node:assert/strict'
import { buckets, clock, count, groups, localDay, rangeLabel, selection } from '../widget/calendar.js'
import { getCommitType } from '../widget/gitday.js'

const timezone = 'America/New_York'
const week = {
  config: { timezone },
  period: 'weekly-2026-12-07',
  changes: Array.from({ length: 6 }, (_, i) => ({
    number: 2 * i + 2,
    merged: '2026-12-12T01:' + (10 + i) + ':00Z',
  })),
}

test('weekly title spans seven calendar days, even across a year boundary', () => {
  assert.equal(rangeLabel(week.period), 'Dec 7–13, 2026')
  assert.equal(rangeLabel('weekly-2026-12-28'), 'Dec 28, 2026 – Jan 3, 2027')
  assert.equal(rangeLabel('daily-2026-12-11'), 'Dec 11, 2026')
})
test('one active day is selected, empty days can be inspected without changing totals', () => {
  assert.equal(selection(week).date, '2026-12-11')
  assert.equal(selection(week, '2026-12-07').prs.length, 0)
  assert.equal(selection(week, '2026-11-30').prs.length, 6)
  assert.deepEqual(
    buckets(week).map((d) => d.prs.length),
    [0, 0, 0, 0, 6, 0, 0],
  )
  assert.throws(() => buckets({ ...week, period: 'daily-2026-12-07' }), /outside report/)
  const calendar = buckets(week).map(({ date, prs }) => ({ date, count: prs.length }))
  assert.equal(buckets({ ...week, calendar })[4].prs.length, 6)
  calendar[0].count = 6
  assert.throws(() => buckets({ ...week, calendar }), /disagree/)
})
test('midnight and both autumn 1:30 instants belong to local calendar days', () => {
  assert.equal(localDay('2026-11-01T03:59:59Z', timezone), '2026-10-31')
  assert.equal(localDay('2026-11-01T04:00:00Z', timezone), '2026-11-01')
  for (const time of ['05', '06'])
    assert.equal(clock('2026-11-01T' + time + ':30:00Z', timezone), '01:30')
})
test('donut segments are exclusive and unsupported groups stay out of the capability count', () => {
  const d = {
    cards: [
      { section: 'M1' },
      { section: 'review' },
      { section: 'other' },
      { section: 'other', qualification: 'unconfirmed' },
    ],
  }
  assert.equal(count(d), 3)
  assert.deepEqual(
    Object.values(groups(d)).map((v) => v.length),
    [1, 1, 1, 1],
  )
})
test('gitday subject classification is descriptive only', () => {
  assert.equal(getCommitType('fix: skip empty patches').type, 'fix')
  assert.equal(getCommitType('add a workflow').type, 'other')
})
