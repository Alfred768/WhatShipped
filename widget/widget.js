// Add a leadership summary above Progress's native report list and Markdown view.
const api = '/api/v1/whatshipped'
const token = () => localStorage.getItem('progress.token')
const panel = document.createElement('section')
panel.id = 'ws-brief'
panel.setAttribute('aria-label', 'WhatShipped leadership summary')
let path = '', next = 0, pending = false, previous = '', selected = -1, version = ''

async function request(route, body) {
  const r = await fetch(api + route, {
    method: body ? 'POST' : 'GET', cache: 'no-store',
    headers: {Authorization:'Bearer ' + token(), 'Content-Type':'application/json'},
    body: body && JSON.stringify(body)
  })
  if (!r.ok) throw Error(r.status === 409 ? 'Evidence changed. Reload this report.' :
    r.status === 401 ? 'Sign in again to refresh the report.' : 'Request failed · HTTP ' + r.status)
  return r.json()
}

function el(tag, cls, value) {
  const n = document.createElement(tag)
  n.className = cls
  if (value != null) n.textContent = value
  return n
}
function link(text, href) {
  const a = el('a','ws-link',text)
  a.href = href
  if (href.startsWith('https://github.com/')) {
    a.target = '_blank'
    a.rel = 'noopener noreferrer'
  }
  return a
}
function button(label, handler, cls='') {
  const b = el('button', cls, label)
  b.type = 'button'
  b.onclick = async () => {
    b.disabled = true
    try { await handler(b) }
    catch (e) { panel.prepend(el('p','ws-warning',e.message)) }
    finally { b.disabled = false }
  }
  return b
}
function local(iso, zone, type) {
  const opts = type === 'day' ? {month:'short',day:'numeric'} :
    {hour:'2-digit',minute:'2-digit',hourCycle:'h23'}
  return new Date(iso).toLocaleString('en-US',{timeZone:zone,...opts})
}

function timeline(data, status) {
  const week = data.period.startsWith('weekly')
  const zone = data.config.timezone
  const buckets = new Map()
  const start = data.period.replace(/^\w+-/,'')
  if (week) {
    for (let i=0; i<7; i++) {
      const date = new Date(start+'T12:00:00Z')
      date.setUTCDate(date.getUTCDate()+i)
      buckets.set(local(date,'UTC','day'),{key:date.toISOString().slice(0,10),prs:[]})
    }
  }
  for (const p of data.changes) {
    const label = local(p.merged,zone,week?'day':'time')
    if (!buckets.has(label)) buckets.set(label,{key:start,prs:[]})
    buckets.get(label).prs.push(p)
  }
  const chart = el('div','ws-chart')
  const detail = el('div','ws-day')
  const frame = el('div','ws-timeline')
  const items = [...buckets.entries()]
  const peak = Math.max(...items.map(([,x])=>x.prs.length),1)
  const focus = i => {
    selected = i
    const [date,group] = items[i]
    const ids = group.prs.map(p=>p.number)
    const cards = data.cards.filter(c=>!c.qualification && c.prs.some(n=>ids.includes(n)))
    const header = el('div','ws-row')
    header.append(el('strong','',date+' · '+ids.length+' merged · '+cards.length+' capabilities'))
    const daily = status.reports['daily-'+group.key]
    if (daily && week) header.append(link('Open daily report →','/reports/'+daily))
    detail.replaceChildren(header)
    for (const c of cards) detail.append(el('p','ws-change',c.title+' — '+c.outcome))
    for (const p of group.prs) {
      const row = el('div','ws-event')
      row.append(el('time','',local(p.merged,zone,'time')),link('#'+p.number,p.url),
        el('span','',p.title),el('small','',p.author))
      detail.append(row)
    }
    if (!ids.length) detail.append(el('p','ws-muted','No recorded merges for this date.'))
    Array.from(chart.children).forEach((bar,j)=>bar.setAttribute('aria-pressed',String(i===j)))
  }
  items.forEach(([label,g],i)=>{
    const b=button('',()=>focus(i),'ws-bar')
    const ink=el('span','ws-ink')
    ink.style.height=Math.max(2,Math.round(46*g.prs.length/peak))+'px'
    b.append(el('strong','',g.prs.length),ink,el('span','',label))
    b.setAttribute('aria-label',label+' · '+g.prs.length+' merged pull requests')
    chart.append(b)
  })
  if (items.length) focus(selected >= 0 && selected < items.length ? selected :
    items.reduce((last,[,g],i)=>g.prs.length?i:last,0))
  frame.append(el('h3','','Merges by '+(week?'day':'minute')+' · '+zone),chart,detail)
  return frame
}

function reviews(data, id) {
  const box = el('div','ws-reviews')
  box.append(el('h3','','Capabilities & milestone decisions'))
  if (!data.cards.length) box.append(el('p','ws-muted','No validated capability summaries yet. See the source timeline and coverage notes.'))
  for (const c of data.cards) {
    const row = el('details','ws-card')
    const heading = el('summary','')
    const goal = data.config.milestones.find(m=>m.id===c.proposal)
    const state = c.qualification?'Needs evidence':c.section==='other' ? 'Other work' : c.section==='review'?'Review '+goal.id:'Confirmed '+goal.id
    heading.append(el('span','ws-state',state),el('strong','',c.title),el('small','',c.prs.map(n=>'#'+n).join(' · ')))
    row.append(heading,el('p','',c.outcome))
    if (goal) {
      row.append(el('p','ws-muted',goal.name+' · '+c.reason))
      const actions = el('div','ws-actions')
      const vote = async action=>{
        await request('/review',{progress_id:id,key:c.key,action})
        location.reload()
      }
      if (c.decision==='undo') actions.append(button('Confirm link',()=>vote('confirm'),'ws-primary'),
        button('Reject link',()=>vote('reject')))
      else actions.append(button('Undo '+(c.decision==='confirm'?'confirmation':'rejection'),()=>vote('undo')))
      row.append(actions)
    }
    for (const f of c.facts) {
      row.append(el('p','ws-fact','PR #'+f.pr+' · '+f.effect))
      for (const s of f.refs) {
        row.append(link(s.path+' · '+(s.side==='R'?'added':'removed')+' line '+s.line+' ↗',s.url),
          el('pre','',s.text))
      }
    }
    box.append(row)
  }
  return box
}

function render(status,data,id) {
  const root = el('div','ws-wrap')
  const last = status.last
  const busy = status.phase!=='waiting' || status.queued
  const head = el('div','ws-row')
  head.append(el('strong','ws-brand','WHATSHIPPED  /  '+status.config.project))
  const sync = button('Sync GitHub', async()=>{
    await request('/sync',{})
    next = 0
    previous = ''
  }, 'ws-primary')
  sync.disabled = busy
  if (busy) sync.textContent = status.queued ? 'Sync queued' : status.phase+'…'
  head.append(sync)
  root.append(head,el('h2','',data?data.config.objective:status.config.objective))
  const stats=el('div','ws-muted',status.last_success ?
    'Last sync '+new Date(status.last_success).toLocaleString()+' · every 15 min while running' :
    'Waiting for the first successful GitHub sync')
  root.append(stats)
  if (!status.configured || last?.last_error) {
    const alert=el('p','ws-warning',last?.last_error ? last.last_error+' · ' : 'Source-only mode · ')
    alert.append(link('Connect DeepSeek','/connect'))
    root.append(alert)
  }
  if (last) {
    const log = el('details','ws-log')
    log.append(el('summary','',last.error || (last.updated+' PR updates in last sync · '+last.calls+' model requests · '+(data?.pending.length??last.pending)+' PRs awaiting evidence review')),
      el('p','',last.model+' · '+(last.tokens||0)+' tokens · '+(last.cache_hits||0)+' cache hits'),
      el('p','',last.mirror ? 'Progress mirror '+last.mirror.head.slice(0,10)+' · '+last.mirror.commits+' commits in Git range' :
         'Mirror unavailable. GitHub PRs are collected separately.'))
    if (last.last_error) log.append(el('p','ws-warning',last.last_error))
    for(const note of last.validation_notes || []) log.append(el('p','ws-warning',note))
    root.append(log)
  }
  if (data) {
    const title = el('div','ws-row')
    title.append(el('strong','',data.period.replace('weekly-','Week of ').replace('daily-','Day of ')),
        link(path==='/reports'?'Open full report →':'All reports →',path==='/reports'?'/reports/'+id:'/reports'))
    root.append(title)
    const goals=el('div','ws-goals')
    for (const m of data.config.milestones) {
      const group=el('div','ws-goal')
      const count=data.cards.filter(c=>c.section===m.id).length
      const waiting=data.cards.filter(c=>c.section==='review' && c.proposal===m.id).length
      group.append(el('strong','',m.id+' · '+m.name),el('p','ws-metric',count+' confirmed · '+waiting+' to review'),
        el('small','',m.next))
      goals.append(group)
    }
    root.append(goals,timeline(data,status),reviews(data,id))
  }
  panel.replaceChildren(root)
}

async function refresh(){
  const main = document.getElementById('main-content')
  const here = location.pathname.replace(/\/$/,'')
  if (!main || !token() || !/^\/reports(\/\d+)?$/.test(here)) {
    panel.remove()
    path = ''
    return
  }
  if (path!==here || !panel.isConnected) {
    selected=-1
    next=0
    previous=''
    version=''
    path=here
    panel.replaceChildren()
    main.before(panel)
  }
  if (pending || Date.now()<next || document.hidden) return
  pending = true
  next = Date.now()+5000
  try {
    const s = await request('/status')
    if (path!==here) return
    const revision=s.last_success || ''
    if (version && version!==revision && s.last?.published) {
      location.reload()
      return
    }
    const fingerprint=JSON.stringify(s)
    if (fingerprint===previous) return
    const latest=Object.keys(s.reports).filter(k=>k.startsWith('weekly-')).sort().pop()
    const id = here==='/reports' ? s.reports[latest] : Number(here.split('/').pop())
    const data = id && Object.values(s.reports).includes(id) ? await request('/reports/'+id) : null
    if (location.pathname.replace(/\/$/,'') !== here || !token()) return
    render(s,data,id)
    previous=fingerprint
    version=revision || 'empty'
  } catch(e) {
    panel.replaceChildren(el('p','ws-warning',e.message))
    previous=''
  } finally { pending=false }
}
setInterval(refresh,650)
refresh()
