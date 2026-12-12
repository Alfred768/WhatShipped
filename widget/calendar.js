// Calendar keys are local dates. Only instants cross time zones.
const dayMs = 86400000
export function localDay(instant, zone) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date(instant))
  const v = Object.fromEntries(parts.map((p) => [p.type, p.value]))
  return [v.year, v.month, v.day].join('-')
}
export function clock(instant, zone, seconds = false) {
  return new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    ...(seconds ? { second: '2-digit' } : {}),
  }).format(new Date(instant))
}
export function dayLabel(date, format = { month: 'short', day: 'numeric' }) {
  return new Date(date + 'T12:00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', ...format })
}
export function bucketDates(period) {
  const date = period.slice(period.indexOf('-') + 1)
  const start = Date.parse(date + 'T12:00:00Z')
  return Array.from({ length: period.startsWith('weekly-') ? 7 : 1 }, (_, i) =>
    new Date(start + i * dayMs).toISOString().slice(0, 10),
  )
}
export function rangeLabel(period) {
  const dates = bucketDates(period),
    a = dates[0],
    b = dates.at(-1)
  const full = (d) => dayLabel(d, { month: 'short', day: 'numeric', year: 'numeric' })
  if (a === b) return full(a)
  if (a.slice(0, 4) !== b.slice(0, 4)) return full(a) + ' – ' + full(b)
  return (
    dayLabel(a) +
    '–' +
    (a.slice(0, 7) === b.slice(0, 7) ? Number(b.slice(8)) : dayLabel(b)) +
    ', ' +
    b.slice(0, 4)
  )
}
export function buckets(data) {
  const all = bucketDates(data.period).map((date) => ({ date, prs: [] }))
  for (const p of data.changes) {
    const day = localDay(p.merged, data.config.timezone)
    const b = all.find((item) => item.date === day)
    if (!b) throw Error('Merge outside report dates. Sync again to refresh the report.')
    b.prs.push(p)
  }
  if (
    data.calendar &&
    (data.calendar.length !== all.length ||
      data.calendar.some((d, i) => d.date !== all[i].date || d.count !== all[i].prs.length))
  ) {
    throw Error('The report calendar and merge timestamps disagree. Refresh the data.')
  }
  return all
}
export function selection(data, preferred) {
  const days = buckets(data)
  return (
    days.find((day) => day.date === preferred) || days.filter((day) => day.prs.length).at(-1) || days[0]
  )
}
export function groups(data) {
  const result = { review: [], confirmed: [], other: [], needs: [] }
  for (const c of data?.cards || []) {
    const key = c.qualification
      ? 'needs'
      : c.section === 'other'
        ? 'other'
        : c.section === 'review'
          ? 'review'
          : 'confirmed'
    result[key].push(c)
  }
  return result
}
export function count(data) {
  return data?.cards.filter((c) => !c.qualification).length || 0
}
