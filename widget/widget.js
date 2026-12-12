import { localDay, clock, dayLabel, rangeLabel, buckets, selection, groups, count } from './calendar.js'
import { getCommitType } from './gitday.js'

const paths = {
  repo: 'M5 4a2 2 0 0 1 2-2h12v16H7a2 2 0 0 0-2 2V4zm0 16a2 2 0 0 0 2 2h12v-4M9 6v7m0-5h5v3m-5-5a1 1 0 1 1 0-.1M14 12a1 1 0 1 1 0-.1',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  link: 'M5 19 19 5M6 5h13v13',
  sync: 'M20 10a8 8 0 0 0-14-4l-2 3m0-5v5h5M4 14a8 8 0 0 0 14 4l2-3m0 5v-5h-5',
  goal: 'M21 12a9 9 0 1 1-9-9m5 9a5 5 0 1 1-5-5m0 5 8-8m-3 3v-4l4-2v5l-4 1Z',
  proof: 'M9 15l6-6m-3.5-2 3-3a4.25 4.25 0 0 1 6 6l-3 3m-5 4-3 3a4.25 4.25 0 0 1-6-6l3-3',
  review: 'M9 5H5a2 2 0 0 0-2 2v13h14v-5M8 16l1-5 10-10 4 4-10 10-5 1zm8-12 4 4',
  week: 'M4 20v-6m6 6V8m6 12V4m5 16H2',
  day: 'M3 6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6zm4-4v5m10-5v5M3 10h18M8 15h3',
  pr: 'M6 8v9m0-9a2.5 2.5 0 1 1 .01 0M6 17a2.5 2.5 0 1 1-.01 0M18 17a2.5 2.5 0 1 1-.01 0M18 17V9q0-4-4-4h-2m3-3-3 3 3 3',
  back: 'M20 12H4m6-6-6 6 6 6',
  close: 'M5 5l14 14M5 19 19 5',
  down: 'M6 9l6 6 6-6',
  right: 'M9 6l6 6-6 6',
  doc: 'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6',
  branch: 'M6 3v14m0 0a2.5 2.5 0 1 1-.01 0M18 8a2.5 2.5 0 1 1 .01 0M6 15q12 0 12-7',
  info: 'M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0M12 11v5m0-9v.5',
}
const icon = (name, n = 17) =>
  `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (x) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[x],
  )
const gh = (href, label) =>
  String(href).startsWith('https://github.com/')
    ? `<a class="out" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(label)}${icon('link', 13)}</a>`
    : esc(label)
const panel = document.createElement('section')
panel.id = 'ws-brief'
panel.setAttribute('aria-label', 'WhatShipped delivery reports')
const dialog = document.createElement('dialog')
dialog.id = 'ws-dialog'
dialog.setAttribute('aria-labelledby', 'ws-dialog-title')
document.body.append(dialog)
const token = () => localStorage.getItem('progress.token')
const api = '/api/v1/whatshipped'
let state,
  report,
  daily,
  selected,
  route = '',
  main,
  stamp = '',
  fetching = false,
  next = 0,
  revision = 0,
  filter = 'all'
let cache = new Map()
async function request(endpoint, payload) {
  const sent = token()
  const res = await fetch(api + endpoint, {
    method: payload ? 'POST' : 'GET',
    headers: { Authorization: 'Bearer ' + sent, 'Content-Type': 'application/json' },
    cache: 'no-store',
    body: payload ? JSON.stringify(payload) : undefined,
  })
  // Let the native Progress client renew an expired session. Never replay writes.
  if (
    endpoint === '/status' &&
    res.status === 401 &&
    token() === sent &&
    !dialog.open &&
    Date.now() - Number(sessionStorage.getItem('ws.refreshAttempt') || 0) > 60000
  ) {
    sessionStorage.setItem('ws.refreshAttempt', String(Date.now()))
    location.reload()
  }
  if (endpoint === '/status' && res.ok) sessionStorage.removeItem('ws.refreshAttempt')
  if (!res.ok)
    throw Error(
      res.status === 409
        ? 'The evidence changed. Reload this report.'
        : res.status === 401
          ? 'Sign in to see the latest report.'
          : 'Report request failed · HTTP ' + res.status,
    )
  return res.json()
}
function load(period) {
  const id = state.reports[period]
  if (!id) return Promise.resolve(null)
  if (!cache.has(id))
    cache.set(
      id,
      request('/reports/' + Number(id)).catch((e) => {
        cache.delete(id)
        throw e
      }),
    )
  return cache.get(id)
}
const latest = (prefix) =>
  Object.keys(state.reports)
    .filter((k) => k.startsWith(prefix + '-'))
    .sort()
    .at(-1)
const repoUrl = () => `https://github.com/${state.config.project}`
const chip = (label, kind) => `<span class="pill ${kind}"><i></i>${esc(label)}</span>`
function masthead() {
  const [owner, repo] = state.config.project.split('/')
  const busy = state.phase !== 'waiting' || state.queued
  return `<div class="ws-top">
    <div class="identity"><a class="owner" href="${esc(repoUrl())}" target="_blank" rel="noopener noreferrer">
      <span class="repo-mark">${icon('repo', 23)}</span><span>${esc(owner)} <b>/</b> <strong>${esc(repo)}</strong></span>${icon('link', 15)}</a>
      <span class="branch">${icon('branch', 14)}${esc(state.config.branch)}</span></div>
    <div class="ops">
      ${report ? `<button class="trace-link" data-action="select-pr">${icon('branch', 15)} Trace a PR</button>` : ''}
      <button class="receipt" data-action="receipt" title="Open sync details">${chip(busy ? 'Syncing' : state.last?.error ? 'Sync failed' : state.last_success ? 'Synced ' + clock(state.last_success, state.config.timezone) : 'Waiting', busy ? 'blue' : state.last?.error ? 'amber' : 'green')}${icon('info', 14)}</button>
      <button class="sync" data-action="sync" ${busy ? 'disabled' : ''}>${icon('sync')} Sync GitHub</button></div>
    </div>
    ${state.last?.error ? `<div class="notice">${esc(state.last.error)} · Showing last saved results</div>` : ''}
    ${!state.configured || state.last?.last_error ? `<div class="notice">${esc(state.last?.last_error || 'DeepSeek disconnected. New merges will show source links until analysis resumes.')} <a href="/connect">Connect DeepSeek</a></div>` : ''}`
}
function goalMap(d) {
  const cfg = d?.config || state.config
  const ms = cfg.milestones
  return `<section class="map" aria-label="Project goal and milestones">
    <div class="goal"><span class="goal-icon">${icon('goal', 25)}</span><div>
      <span class="kicker">Project goal</span><h1>${esc(cfg.objective)}</h1></div></div>
    <svg class="branches" viewBox="0 0 1000 38" preserveAspectRatio="none" aria-hidden="true">
      <path d="M500 0V38"/>${ms
        .map((m, i) => {
          const x = (1000 * (i + 0.5)) / ms.length
          return x === 500 ? '' : `<path d="M500 0V18H${x}V38"/>`
        })
        .join('')}</svg>
    <div class="milestones" style="--cols:${ms.length}">${ms
      .map((m, i) => {
        const proposed = (d?.cards || []).filter(
          (c) => c.section === 'review' && c.proposal === m.id,
        ).length
        const confirmed = (d?.cards || []).filter((c) => c.section === m.id).length
        const status = [confirmed ? confirmed + ' linked' : '', proposed ? proposed + ' to review' : '']
          .filter(Boolean)
          .join(' · ')
        return `<button class="milestone tile" data-action="goal" data-idx="${i}">
        <span class="milestone-top"><span class="ms-mark">${icon(['proof', 'review', 'sync'][i % 3], 17)}${esc(m.id)}</span>
        ${chip(status || 'No links yet', proposed ? 'amber' : confirmed ? 'green' : 'quiet')}</span>
        <span class="ms-title">${esc(m.name)}${icon('right', 16)}</span></button>`
      })
      .join('')}</div>
  </section>`
}
function chart(d) {
  const columns = buckets(d),
    peak = Math.max(1, ...columns.map((b) => b.prs.length))
  const today = localDay(new Date(), d.config.timezone)
  return `<div class="week-chart" role="group" aria-label="Merged pull requests by local day">${columns
    .map(({ date, prs }, i) => {
      const future = date > today && !prs.length,
        name = dayLabel(date, { weekday: 'short' }),
        value = prs.length
      return `<button data-action="day" data-date="${date}" class="day-bar ${future ? 'future' : ''}" aria-pressed="${date === selected}" aria-label="${dayLabel(date)}, ${future ? 'upcoming' : value + ' merged PRs'}" ${future ? 'disabled' : ''}>
      <span class="bar-plot"><span class="bar-value">${future ? '–' : value}</span>
        <span class="bar-fill ${value ? '' : 'empty'}" style="--height:${value ? (value / peak) * 76 + '%' : '3px'};--delay:${i * 42}ms"></span></span>
      <span class="bar-label">${name} <b>${Number(date.slice(8))}</b></span></button>`
    })
    .join('')}</div>`
}
const labels = {
  confirmed: 'Confirmed links',
  review: 'Links to review',
  other: 'Other work',
  needs: 'Needs evidence',
}
function donut(d) {
  const g = groups(d)
  let at = 0
  const segments = [],
    legend = []
  const total = d.cards.length
  for (const k of ['confirmed', 'review', 'other', 'needs']) {
    const n = g[k].length
    if (k === 'needs' && !n) continue
    if (n) {
      const length = (100 * n) / total
      segments.push(
        `<circle class="seg ${k}" cx="64" cy="64" r="51" pathLength="100" stroke-dasharray="${Math.max(0, length - (length === 100 ? 0 : 1.2))} 100" stroke-dashoffset="${-at}"/>`,
      )
      at += length
    }
    legend.push(
      `<button data-action="segment" data-group="${k}" ${n ? '' : 'disabled'}><i class="${k}"></i>${labels[k]}<b>${n}</b>${icon('right', 14)}</button>`,
    )
  }
  return `<div class="breakdown"><div class="ring">
    <svg viewBox="0 0 128 128" role="img" aria-label="Capability groups by milestone decision"><circle cx="64" cy="64" r="51"/>${segments.join('')}</svg>
    <div><strong>${total}</strong><small>${g.needs.length ? 'groups' : 'capabilities'}</small></div></div>
    <div class="legend">${legend.join('')}</div></div>`
}
function header(weekly, d) {
  const label = weekly ? 'Weekly report' : 'Daily report'
  const cap = weekly ? 'week' : 'day'
  return `<div class="period-head"><div><div class="eyebrow">${icon(cap)}${label}</div>
    <h2>${weekly ? rangeLabel(d.period) : dayLabel(selected, { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' })}</h2></div>
    <span class="total">${icon('pr', 16)}${d?.changes.length || 0} merged</span></div>`
}
function weeklyCard(d) {
  const active = buckets(d).filter((b) => b.prs.length)
  const note =
    active.length === 1
      ? `All ${d.changes.length} merged on ${dayLabel(active[0].date)}`
      : `${active.length} active days`
  return `<article class="period weekly tile">${header(true, d)}
    ${chart(d)}<div class="period-bottom"><span>${note}</span>
    <a href="/reports/${Number(state.reports[d.period])}">Open weekly report ${icon('arrow')}</a></div></article>`
}
function dailyCard(d) {
  if (!d && report) {
    const day = buckets(report).find((b) => b.date === selected)
    if (day?.prs.length) {
      return `<article class="period daily tile">${header(false, { changes: day.prs })}
        <div class="nothing">${icon('day', 28)}<strong>Daily report pending</strong>
        <span>These merges are already in the weekly report.</span></div></article>`
    }
  }
  if (!d)
    return `<article class="period daily tile">${header(false, null)}
    <div class="nothing">${icon('day', 28)}<strong>No merges on ${dayLabel(selected)}</strong>
    <span>Choose a day with activity in the weekly chart.</span></div></article>`
  const time = (p) => clock(p.merged, d.config.timezone)
  return `<article class="period daily tile">${header(false, d)}${donut(d)}
    <div class="period-bottom"><span>${time(d.changes[0])}${d.changes.length > 1 ? ' – ' + time(d.changes.at(-1)) : ''} · ${esc(d.config.timezone.split('/').at(-1).replaceAll('_', ' '))}</span>
    <a href="/reports/${Number(state.reports[d.period])}">Open daily report ${icon('arrow')}</a></div></article>`
}
function summary() {
  if (!report)
    return `<div class="tile nothing">${icon('sync', 27)}<strong>${state.last ? 'No matching merges' : 'Reading the repository'}</strong><span>Only PRs merged into ${esc(state.config.branch)} appear here.</span></div>`
  const choices = Object.keys(state.reports)
    .filter((k) => k.startsWith('weekly-'))
    .sort()
    .reverse()
  return `<div class="report-line"><h2>Delivery updates</h2><span>${esc(report.config.timezone.split('/').at(-1).replaceAll('_', ' '))} time</span>
    ${choices.length > 1 ? `<select aria-label="Reporting week" id="ws-week">${choices.map((k) => `<option value="${esc(k)}" ${k === report.period ? 'selected' : ''}>${rangeLabel(k)}</option>`).join('')}</select>` : ''}</div>
    <div class="periods">${weeklyCard(report)}${dailyCard(daily)}</div>`
}
function cardRow(d, c) {
  const idx = d.cards.indexOf(c)
  const goal = d.config.milestones.find((g) => g.id === c.proposal)
  const tag = c.qualification
    ? 'Needs evidence'
    : c.section === 'review'
      ? 'Review ' + goal?.id
      : c.section === 'other'
        ? 'Other work'
        : c.section + ' linked'
  return `<button class="result" data-action="capability" data-idx="${idx}" data-period="${esc(d.period)}">
    <span class="result-name">${esc(c.title)}</span><span class="sources">${c.prs.map((n) => '#' + Number(n)).join(' · ')}</span>
    ${chip(tag, c.section === 'review' || c.qualification ? 'amber' : c.section === 'other' ? 'quiet' : 'green')}${icon('right', 16)}</button>`
}
function highlights(d, full = false) {
  if (!d) return ''
  const order = (c) => (c.qualification ? 4 : c.section === 'review' ? 0 : c.section === 'other' ? 2 : 1)
  const cards = [...d.cards].sort((a, b) => order(a) - order(b) || b.prs.length - a.prs.length)
  const show =
    full && filter === 'selected'
      ? cards.filter((c) =>
          buckets(d)
            .find((b) => b.date === selected)
            ?.prs.some((p) => c.prs.includes(p.number)),
        )
      : cards
  return `<section class="tile results"><div class="report-line"><h2>${full ? 'Capabilities' : 'Weekly highlights'}</h2>
    ${!full ? `<span>${count(d)} capabilities · ${groups(d).review.length} links to review</span>` : ''}
    ${full && d.period.startsWith('weekly') ? `<button data-action="scope">${filter === 'selected' ? 'Show entire week' : 'Only ' + dayLabel(selected)}</button>` : ''}</div>
    ${
      show
        .slice(0, full ? undefined : 3)
        .map((c) => cardRow(d, c))
        .join('') ||
      `<p class="muted">${d.cards.length ? 'No capability for this date.' : 'Waiting for validated observations.'}</p>`
    }
    ${d.pending.length ? `<div class="pending">Awaiting source review ${d.pending.map((n) => traceButton(d, n)).join(' ')}</div>` : ''}
    ${!full && show.length > 3 ? `<a class="more" href="/reports/${Number(state.reports[d.period])}">View all ${show.length} items ${icon('arrow')}</a>` : ''}</section>`
}
function events(d) {
  const all = d.changes.map((p) => {
    const type = getCommitType(p.title.toLowerCase()).type
    return `<li><time>${clock(p.merged, d.config.timezone, true)}</time><span class="pin"></span>
      <div>${gh(p.url, '#' + p.number + ' · ' + p.title)}
      <small>${esc(p.author)}${type !== 'other' ? ' · ' + esc(type) : ''} · ${p.files} files · ${gh('https://github.com/' + p.repo + '/commit/' + p.sha, p.sha.slice(0, 8))}
      ${p.tickets.map((t) => gh('https://github.com/' + p.repo + '/issues/' + t.number, 'Issue #' + t.number)).join(' ')}
      ${p.document ? gh(p.document.url, 'Project notes') : ''}${traceButton(d, p.number)}</small></div></li>`
  })
  return `<section class="tile timeline"><div class="report-line"><h2>Merge timeline · ${rangeLabel(d.period)}</h2><span>${esc(d.config.timezone)}</span></div><ol>${all.join('')}</ol></section>`
}
function focusCard(d) {
  const lead = d.cards
    .filter((c) => !c.qualification && c.outcome)
    .sort((a, b) => b.prs.length - a.prs.length)[0]
  return `<article class="tile focus"><div class="eyebrow">${icon('goal')} ${d.period.startsWith('weekly') ? 'Weekly' : 'Daily'} highlight</div>
    <h3>${lead ? esc(lead.outcome) : 'No supported summary yet. Inspect the merge timeline below.'}</h3>
    ${lead ? `<button class="proof-link" data-action="capability" data-period="${esc(d.period)}" data-idx="${d.cards.indexOf(lead)}">View evidence · ${lead.prs.map((n) => '#' + Number(n)).join(' · ')} ${icon('arrow')}</button>` : ''}
    <div class="next-row"><strong>${count(d)}</strong> capabilities <strong>${groups(d).review.length}</strong> links to review</div>
    </article>`
}
function detail(d) {
  if (!d) return ''
  const weekly = d.period.startsWith('weekly')
  return `<div class="detail-bar"><a href="/reports">${icon('back')} Overview</a><span>${esc(d.config.project)}</span></div>
    <div class="periods detail"><article class="tile period ${weekly ? 'weekly' : 'daily'}">${header(weekly, d)}
      ${weekly ? chart(d) : donut(d)}
      <div class="period-bottom"><span>${esc(d.config.timezone)}</span>
      ${weekly && daily ? `<a href="/reports/${Number(state.reports[daily.period])}">Open ${dayLabel(selected)} ${icon('arrow')}</a>` : ''}</div></article>
      ${focusCard(d)}
    </div>
    ${highlights(d, true)}
    ${weekly ? (daily ? events(daily) : `<p class="muted">No merges recorded on ${dayLabel(selected)}.</p>`) : events(d)}`
}

function openSheet(label, title, body) {
  dialog.innerHTML = `<header><span class="kicker">${esc(label)}</span><button data-action="close" aria-label="Close">${icon('close', 20)}</button></header>
    <h2 id="ws-dialog-title">${esc(title)}</h2>${body}`
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}
function goalSheet(i) {
  const m = (report?.config || state.config).milestones[i]
  const links = report?.cards.filter((c) => c.proposal === m.id && c.decision !== 'reject') || []
  openSheet(
    'Milestone ' + m.id,
    m.name,
    `<h3>Acceptance criterion</h3><p>${esc(m.criterion)}</p><h3>Next check</h3><p>${esc(m.next)}</p>
    <h3>${report ? rangeLabel(report.period) : 'This period'}</h3>${links.map((c) => cardRow(report, c)).join('') || '<p>No proposed or confirmed links this week.</p>'}
    <p class="muted">A confirmed link records relevance to this goal. Completion needs separate evidence.</p>`,
  )
}
function capabilitySheet(d, index) {
  const c = d.cards[index],
    goal = d.config.milestones.find((m) => m.id === c.proposal)
  const action = (op, label) =>
    `<button class="${op === 'confirm' ? 'sync' : 'action'}" data-action="vote" data-idx="${index}" data-period="${esc(d.period)}" data-op="${op}">${label}</button>`
  const content = c.facts
    .map((f) => {
      const p = d.changes.find((p) => p.number === f.pr)
      return `<article class="proof">${gh(p.url, 'PR #' + p.number)} · ${esc(p.author)} · ${gh('https://github.com/' + p.repo + '/commit/' + p.sha, p.sha.slice(0, 8))}
      <p>${esc(f.effect)}</p>
      ${f.refs.map((s) => `${gh(s.url, s.path + ' · ' + (s.side === 'R' ? 'added' : 'removed') + ' L' + s.line)}<pre>${esc(s.text)}</pre>`).join('')}
      ${p.tickets.map((t) => gh('https://github.com/' + p.repo + '/issues/' + t.number, '#' + t.number + ' ' + t.title)).join(' ')}
    </article>`
    })
    .join('')
  openSheet(
    'Capability · ' + rangeLabel(d.period),
    c.title,
    `<p>${esc(c.outcome)}</p>
    ${
      goal
        ? `<section class="decision"><h3>${esc(goal.id)} · ${esc(goal.name)}</h3><p>${esc(c.reason)}</p><div>
    ${c.decision === 'undo' ? action('confirm', 'Confirm link') + action('reject', 'Reject link') : action('undo', c.decision === 'confirm' ? 'Undo confirmation' : 'Undo rejection')}</div></section>`
        : ''
    }
    <div class="trace-chips">${c.prs.map((n) => traceButton(d, n)).join('')}</div>
    <h3>Source evidence</h3>${content}`,
  )
}
function traceButton(d, n) {
  return `<button class="trace-link" data-action="trace-pr" data-number="${Number(n)}" data-period="${esc(d.period)}">${icon('branch', 14)} Trace #${Number(n)}</button>`
}
function choosePR(d) {
  openSheet(
    'Source → report · ' + rangeLabel(d.period),
    'Trace a pull request',
    `<p>Choose a merge to see its patch, analysis and report links.</p>` +
      d.changes
        .slice()
        .reverse()
        .map(
          (
            p,
          ) => `<button class="pr-option" data-action="trace-pr" data-number="${p.number}" data-period="${esc(d.period)}"><strong>#${p.number}</strong>
      <span>${esc(p.title)}<small>${dayLabel(localDay(p.merged, d.config.timezone))} · ${clock(p.merged, d.config.timezone)} · ${esc(p.author)}</small></span>${icon('right')}</button>`,
        )
        .join(''),
  )
}
function originLabel(step) {
  if (step.mode === 'generated')
    return 'New model response' + (step.tokens ? ' · ' + Number(step.tokens) + ' tokens' : '')
  if (step.mode === 'revalidated') return 'Saved response · citations rechecked after reindexing'
  if (step.mode === 'cached') return 'Saved model response'
  if (step.mode === 'pending') return 'Awaiting valid analysis'
  return 'No recorded model receipt'
}
async function trail(d, n, button) {
  const p = d.changes.find((item) => item.number === n)
  button.disabled = true
  const t = await request('/reports/' + Number(state.reports[d.period]) + '/trace/' + n)
  button.disabled = false
  if (!button.isConnected || (dialog.contains(button) && !dialog.open)) return
  const cards = d.cards.filter((c) => t.capabilities.includes(c.key))
  if (t.sha !== p.sha || cards.length !== t.capabilities.length)
    throw Error('Report changed during the lookup. Reload to see the latest evidence.')
  const step = (name, label, text, warn = false) =>
    `<li class="${warn ? 'attention' : ''}"><span>${icon(name, 18)}</span><div><strong>${esc(label)}</strong><small>${esc(text)}</small></div></li>`
  const profile = {
    legacy: 'Earlier grouping rules',
    gitday: 'gitday daily guidance',
    gitreflect: 'gitreflect weekly guidance',
  }[t.grouping.profile]
  const ok = t.cited > 0 && t.matched === t.cited
  const time = clock(p.merged, d.config.timezone, true)
  const issues = p.tickets.map((ticket) =>
    gh('https://github.com/' + p.repo + '/issues/' + ticket.number, 'Issue #' + ticket.number),
  )
  const grouping = profile ? `${profile} · ${originLabel(t.grouping)}` : 'Individual observations only'
  openSheet(
    'Source → report · ' + rangeLabel(d.period),
    'PR #' + n + ' · ' + p.title,
    `<div class="trace-chips">${gh(p.url, 'GitHub PR')}${gh('https://github.com/' + p.repo + '/commit/' + p.sha, p.sha.slice(0, 8))}${issues.join('')}${p.document ? gh(p.document.url, 'Project notes') : ''}</div>
    <ol class="trail">
      ${step('pr', 'Merged into ' + d.config.branch, dayLabel(localDay(p.merged, d.config.timezone)) + ' · ' + time + ' · ' + d.config.timezone + ' · ' + p.author)}
      ${step('doc', t.indexed + ' of ' + t.files + ' file patches indexed', 'PR-Agent line numbering · ' + p.gaps.length + ' coverage notes', !t.indexed)}
      ${step('proof', t.cited ? t.matched + ' of ' + t.cited + ' cited lines matched' : 'No cited lines yet', originLabel(t.analysis), !ok)}
      ${step('goal', t.pending ? 'Needs source review' : cards.length + ' report ' + (cards.length === 1 ? 'entry' : 'entries'), grouping, t.pending || !profile)}
    </ol>
    ${p.gaps.length ? `<details class="notes"><summary>Coverage notes (${p.gaps.length})</summary>${p.gaps.map((g) => `<p>${esc(g)}</p>`).join('')}</details>` : ''}
    <h3>Where this PR appears</h3>${cards.map((c) => cardRow(d, c)).join('') || '<p>This merge is in the timeline. No supported capability yet.</p>'}
    <p class="muted">Line checks compare citations to the stored diff at this revision. Open a capability to review the interpretation.</p>`,
  )
}
function receipt() {
  const last = state.last || {}
  const fields = [
    ['Repository', state.config.project],
    [
      'Last successful sync',
      state.last_success ? new Date(state.last_success).toLocaleString() : 'Waiting',
    ],
    ['Sync interval', '15 min while running'],
    ['PRs indexed this run', last.updated ?? '—'],
    ['Model', last.model || '—'],
    ['Requests this run', last.calls ?? '—'],
    ['Cached responses', last.cache_hits ?? '—'],
    ['Tokens this run', last.tokens ?? '—'],
    ['Git mirror', last.mirror?.head?.slice(0, 10) || 'Unavailable'],
  ]
  openSheet(
    'GitHub & DeepSeek',
    'Sync details',
    `<dl>${fields.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
    <p class="muted">Counts here describe the last sync. The charts count merges by local date.</p>
    <a href="/connect">Manage DeepSeek ${icon('arrow')}</a>`,
  )
}
function nativeList() {
  if (!main) return
  // Older Progress records stored the Monday key as if it were the report date.
  const labelLegacy = (heading, period) => {
    if (!heading || !period || !/^\d{4}-\d\d-\d\d · (Weekly|Daily)/.test(heading.textContent)) return
    const label = (period.startsWith('weekly') ? 'Weekly' : 'Daily') + ' report · ' + rangeLabel(period)
    heading.setAttribute('data-ws-title', label)
    heading.setAttribute('aria-label', label)
  }
  for (const a of main.querySelectorAll('a[href^="/reports/"]')) {
    const key = Object.keys(state.reports).find(
      (k) => '/reports/' + state.reports[k] === a.getAttribute('href'),
    )
    labelLegacy(a.querySelector('h2'), key)
  }
  if (route !== '/reports') labelLegacy(main.querySelector('h3'), report?.period)
  for (const el of main.querySelectorAll('time ~ span,span:has(time) ~ span')) {
    if (/^(whatshipped-)?(weekly|daily)-\d{4}-/.test(el.textContent.trim()))
      el.setAttribute('data-ws-type', '')
  }
}
function render() {
  const home = route === '/reports'
  if (!home && !report) {
    panel.replaceChildren()
    main.classList.remove('ws-folded')
    return
  }
  const opened = !main.classList.contains('ws-folded')
  panel.innerHTML = `${home ? masthead() + goalMap(report) + summary() + highlights(report) : detail(report)}
    <button class="archive tile" data-action="archive" aria-expanded="${opened}">${icon('doc')} ${home ? 'Report history' : 'Full technical report'}${icon('down')}</button>`
  nativeList()
}
function errorText(msg) {
  const warning = document.createElement('div')
  warning.className = 'notice'
  warning.textContent = msg
  ;(dialog.open ? dialog : panel).prepend(warning)
}
async function choose(date) {
  const rev = ++revision
  const d = await load('daily-' + date)
  if (rev !== revision) return
  selected = date
  daily = d
  if (route === '/reports') {
    panel
      .querySelectorAll('.day-bar')
      .forEach((el) => el.setAttribute('aria-pressed', String(el.dataset.date === date)))
    panel.querySelector('.daily').outerHTML = dailyCard(d)
  } else {
    filter = 'selected'
    render()
  }
}
async function act(e) {
  const b = e.target.closest('button[data-action]')
  if (!b || b.disabled) return
  const { action, idx, period, op, group, date } = b.dataset
  try {
    if (action === 'close') dialog.close()
    if (action === 'archive') {
      const show = !main.classList.toggle('ws-folded')
      b.setAttribute('aria-expanded', String(show))
      nativeList()
      if (show) b.scrollIntoView({ block: 'nearest' })
    }
    if (action === 'select-pr') choosePR(report)
    if (action === 'trace-pr')
      await trail(period === report.period ? report : daily, Number(b.dataset.number), b)
    if (action === 'receipt') receipt()
    if (action === 'goal') goalSheet(Number(idx))
    if (action === 'scope') {
      filter = filter === 'all' ? 'selected' : 'all'
      render()
    }
    if (action === 'segment') {
      const items = groups(daily)[group]
      openSheet(rangeLabel(daily.period), labels[group], items.map((c) => cardRow(daily, c)).join(''))
    }
    if (action === 'capability') capabilitySheet(period === report.period ? report : daily, Number(idx))
    if (action === 'day') await choose(date)
    if (action === 'sync') {
      b.disabled = true
      await request('/sync', {})
      stamp = ''
      next = 0
      await refresh()
    }
    if (action === 'vote') {
      const d = period === report.period ? report : daily
      const key = d.cards[Number(idx)].key
      b.disabled = true
      await request('/review', { progress_id: state.reports[period], key, action: op })
      location.reload()
    }
  } catch (e) {
    b.disabled = false
    errorText(e.message)
  }
}
panel.addEventListener('click', act)
dialog.addEventListener('click', act)
panel.addEventListener('change', async (e) => {
  if (e.target.id !== 'ws-week') return
  const rev = ++revision
  try {
    const week = await load(e.target.value)
    const day = selection(week).date,
      detail = await load('daily-' + day)
    if (rev !== revision) return
    report = week
    selected = day
    daily = detail
    render()
  } catch (err) {
    errorText(err.message)
  }
})
let version = null
async function refresh() {
  const current = document.getElementById('main-content'),
    here = location.pathname.replace(/\/$/, '')
  if (!current || !token() || !/^\/reports(\/\d+)?$/.test(here)) {
    main?.classList.remove('ws-folded', 'ws-native')
    panel.remove()
    dialog.close()
    route = ''
    return
  }
  if (route !== here || main !== current || !panel.isConnected) {
    revision++
    route = here
    main = current
    report = daily = null
    stamp = ''
    next = 0
    version = null
    filter = 'all'
    cache.clear()
    dialog.close()
    panel.innerHTML = '<div class="ws-loading" role="status">Loading report…</div>'
    main.before(panel)
    main.classList.add('ws-folded', 'ws-native')
  }
  // Keep the displayed card and its review target together until a drawer closes.
  if (fetching || Date.now() < next || document.hidden || dialog.open) return
  fetching = true
  next = Date.now() + 8000
  const rev = revision
  try {
    const result = await request('/status')
    if (rev !== revision || dialog.open) return
    const fingerprint = JSON.stringify(result)
    if (fingerprint === stamp) {
      nativeList()
      return
    }
    if (version !== null && version !== result.last_success && result.last?.published && !dialog.open) {
      location.reload()
      return
    }
    state = result
    cache.clear()
    const key =
      here === '/reports'
        ? report?.period || latest('weekly')
        : Object.keys(state.reports).find((k) => '/reports/' + state.reports[k] === here)
    const d = key ? await load(key) : null
    if (rev !== revision) return
    const day = d ? selection(d, selected).date : null
    const detail = day ? await load('daily-' + day) : null
    if (rev !== revision || !token() || dialog.open) return
    report = d
    daily = detail
    selected = day
    version = result.last_success || ''
    stamp = fingerprint
    render()
    if (state.phase !== 'waiting' || state.queued) next = Date.now() + 1400
  } catch (e) {
    main?.classList.remove('ws-folded')
    panel.replaceChildren()
    errorText(e.message)
    stamp = ''
  } finally {
    fetching = false
  }
}
setInterval(refresh, 550)
refresh()
