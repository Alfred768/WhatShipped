import {useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Stack,CalendarBlank,CaretDown,Copy,Check,ArrowUpRight,FileCode,GitPullRequest,GitCommit,
  ArrowRight,X,Info,LinkSimple,ArrowCounterClockwise,CheckCircle,Clock,FileText,
  Sparkle,Flag,GitBranch,GithubLogo,Paperclip,ChartBar,ClipboardText,DownloadSimple,ArrowSquareOut,
  ArrowsClockwise,WarningCircle,FolderOpen} from '@phosphor-icons/react'
import {type Report,type Decision,type Card,period,category,evidence,summary,exportText,nameOf,localDecision,when} from './model'

const snapshots: Report[]=JSON.parse(document.getElementById('snapshots')!.textContent!)
const offline=snapshots.length>0
const repo='https://github.com/Alfred768/WhatShipped'
const firstWeek=['2026-12-07','2026-12-12'] as const
const uniq=<T,>(xs:T[])=>[...new Set(xs)]
const key='whatshipped.review.v1'
function cached(report:Report):Report{
  try{return {...report,decisions:{...report.decisions,...JSON.parse(localStorage.getItem(key)||'{}')}}}
  catch{return report}
}
async function api(path:string,body?:unknown):Promise<Report>{
  const response=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  const data=await response.json()
  if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check the date range and try again.')
  return data
}
type Panel={type:'source';card:Card}|{type:'about'}|{type:'copy'}|{type:'dates'}
function Drawer({report:r,panel,close,generate}:{report:Report;panel:Panel;close:()=>void;generate:(s:string,e:string)=>void}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{ref.current!.showModal();document.body.style.overflow='hidden';return ()=>{document.body.style.overflow=''}},[])
  const c=panel.type==='source'?panel.card:null
  return <dialog ref={ref} aria-labelledby="drawer-title" onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}>
    <div className="detail">
      <div className="spread"><span className="eyebrow">{c?'Source evidence':'WhatShipped'}</span><button aria-label="Close" className="quiet" onClick={close}><X size={22}/></button></div>
      {c&&<><h2 id="drawer-title">{c.title}</h2><p>{c.body}</p>
        {evidence(r,c).map(x=><section className="excerpt" key={x.id}>
          <div className="meta"><GitCommit size={17}/>{(x.origin??x.sha).slice(0,8)} · {when(x.date)} · {x.author}</div>
          <h3>{x.subject}</h3>
          {x.origin&&x.origin!==x.sha&&<p className="fine">Local commit {x.sha.slice(0,12)} · Matching GitHub merge {x.origin.slice(0,12)}</p>}
          {x.links.map(l=><a className="pr" href={l.url} key={l.url} target="_blank" rel="noreferrer">{l.kind} #{l.number} · {l.title} <ArrowUpRight size={14}/></a>)}
          {x.note&&<details><summary><FileText size={15}/>{x.item} · Project note</summary><p>{x.note}</p></details>}
          {r.observations.filter(o=>o.change===x.id&&c.members.includes(o.id)).map(o=><p className="obs" key={o.id}>{o.summary}</p>)}
          {x.clips.map((s,i)=><details key={i} open={i===(r.observations.find(o=>o.change===x.id&&c.members.includes(o.id))?.clip??0)}>
            <summary><FileCode size={15}/>{s.path} · L{s.start}–{s.end}</summary>
            <pre>{s.text.split('\n').map((line,n)=><span className={r.observations.some(o=>o.change===x.id&&c.members.includes(o.id)&&o.clip===i&&o.quote&&line.includes(o.quote))?'cited':''} key={n}><i>{s.start+n}</i>{line}{'\n'}</span>)}</pre>
            {s.url&&<a href={s.url} target="_blank" rel="noreferrer">View on GitHub <ArrowSquareOut size={14}/></a>}
          </details>)}
        </section>)}
        <p className="fine">Highlighted text marks a cited line. Only selected changed lines are shown. A code excerpt alone cannot prove deployment.</p></>}
      {panel.type==='about'&&<><h2 id="drawer-title">Report details</h2>
        <p>{r.repo} · main · {r.head?.slice(0,9)??'No revision'} · UTC</p>
        <h3>Scope</h3><p>Selected main-branch changes from {period(r)}. The collection uses selected excerpts, first-parent history and linked work items. Setup, archive and maintenance commits marked as context are excluded. Production availability is unconfirmed.</p>
        <h3>{r.mode}</h3>
        <p>{r.mode.includes('Saved')?'Codex prepared the saved observations and groups from this project’s own changes. Each quote is checked against a pinned source. ':''}
        {offline?'This portable report rebuilds from saved data. Reviews stay in this browser.':'The local service stores review decisions in SQLite. New model calls require a configured local model.'}</p>
        <p>Generated {new Date(r.created).toLocaleString('en-US')}. {r.usage.calls} model calls during assembly · {r.usage.cache_hits} cache hits · {r.usage.seconds}s.</p>
        {r.usage.calls>0&&<p>{r.usage.prompt_eval_count} input tokens · {r.usage.eval_count} output tokens reported.</p>}
        <h3>Verification</h3>
        {r.goals.map(g=><section className="proof" key={g.id}><strong>{g.name} · {g.status}</strong><p>{g.criterion}</p><code>{g.check}</code><p>{g.reason} {g.delta}.</p></section>)}
        {r.checks.sha&&<p>Local test run · {r.checks.sha.slice(0,12)} · {r.checks.at}</p>}
        {r.warnings.map(w=><p key={w}>{w}</p>)}
        <h3>Who did what</h3><p>Gaoyi Wu defined the problem, audience, workflow and acceptance goals. OpenAI Codex implemented the prototype and prepared its saved AI draft. Commit metadata identifies the account or author on each source.</p>
      </>}
      {panel.type==='dates'&&<><h2 id="drawer-title">Reporting period</h2>
        {offline?<><p>Available snapshots from the project's own history.</p>{snapshots.map(s=><button className="option" key={s.id} onClick={()=>generate(s.start,s.end)}>{period(s)} {r.id===s.id&&<Check/>}</button>)}</>:
        <form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget); generate(String(f.get('start')),String(f.get('end')))}}><p>Up to 31 days, in UTC. A period with no changes will have an empty report.</p>
        <label>From<input required name="start" type="date" defaultValue={r.start}/></label>
        <label>Through<input required name="end" type="date" defaultValue={r.end}/></label>
        <button className="solid">Generate report</button>
        <button className="option" type="button" onClick={()=>generate(...firstWeek)}>Replay the original build week <ArrowRight/></button></form>}</>}
      {panel.type==='copy'&&<><h2 id="drawer-title">Copy this report</h2><textarea readOnly ref={el=>{if(el)el.select()}} value={exportText(r)}/></>}
    </div></dialog>
}
function App(){
  const [report,setReport]=useState<Report|null>(()=>offline?cached(snapshots[0]):null)
  const [panel,show]=useState<Panel|null>(null),[busy,setBusy]=useState(false),[notice,notify]=useState(''),[error,fail]=useState('')
  const [filter,setFilter]=useState('all')
  async function run(task:()=>Promise<Report>,message:string){
    setBusy(true);fail('');show(null)
    try{setReport(await task());setFilter('all');notify(message)}catch(e){fail(e instanceof Error?e.message:'Check the local connection and retry.')}
    finally{setBusy(false)}
  }
  useEffect(()=>{if(!offline)void run(()=>api('latest'),'')},[])
  useEffect(()=>{if(notice){const t=setTimeout(()=>notify(''),3200);return ()=>clearTimeout(t)}},[notice])
  if(!report)return <main className="wrap empty">{error?<><p>{error}</p><button className="solid" onClick={()=>run(()=>api('latest'),'')}>Retry</button></>:<p>Reading the latest report…</p>}</main>
  const r=report
  const info=()=>show({type:'about'})
  const open=(card:Card)=>show({type:'source',card})
  function generate(start=r.start,end=r.end){
    void run(async()=>{
      if(!offline)return api("reports",{start,end})
      const saved=snapshots.find(t=>t.start===start&&t.end===end)!
      return {...cached(saved),decisions:{...cached(saved).decisions,...r.decisions}}
    },offline?'Report rebuilt from saved evidence.':'Report generated from main.')
  }
  function review(c:Card,action:Decision){
    let message=action==='undo'?'Decision undone.':action==='confirm'?'Link confirmed. Report updated.':'Link rejected. Contribution retained under Other contributions.'
    if(offline){
      const next=localDecision(r,c.key,action)
      try{const all=JSON.parse(localStorage.getItem(key)||'{}');all[c.key]=action;localStorage.setItem(key,JSON.stringify(all))}
      catch{message+=' Changes last for this session only.'}
      setReport(next);setFilter('all');notify(message)
    }else void run(()=>api('reports/'+r.id+'/review',{key:c.key,action}),message)
  }
  async function copy(){
    try{await navigator.clipboard.writeText(exportText(r));notify('Report copied with source references.')}
    catch{show({type:'copy'})}
  }
  function download(){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([exportText(r)],{type:'text/plain'}))
    a.download='WhatShipped-'+r.start+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  const pending=r.cards.filter(c=>category(r,c)==='pending')
  const proposed=r.cards.filter(c=>c.candidate)
  const matches=r.cards.filter(c=>filter==='all'||category(r,c)===filter)
  const related=matches.filter(c=>category(r,c)!=='other')
  const other=matches.filter(c=>category(r,c)==='other')
  const prCount=uniq(r.changes.flatMap(x=>x.links.filter(l=>l.kind==='Pull request').map(l=>l.number))).length
  function entry(c:Card,index:number){
    const items=evidence(r,c),Icon=[ClipboardText,LinkSimple,FolderOpen,ChartBar][index%4]
    const cat=category(r,c),isMerged=items.every(x=>x.links.some(l=>l.kind==='Pull request'))
    return <article key={c.key}><div className="box"><Icon size={22} weight="duotone"/></div><div>
      <div className="tags"><span className={'chip '+(isMerged?'merged':'')}>{isMerged?'Merged':'In code'}</span><span className={cat==='pending'?'amber':''}>{nameOf(r,cat)}</span></div>
      <h3><button className="headline" onClick={()=>open(c)}>{c.title}</button></h3><p>{c.body}</p>
      <div className="spread foot"><span>{c.authors.join(', ')}{items.every(x=>x.origin)&&!c.authors.includes('OpenAI Codex')?' · Implemented by Codex':''}</span><button onClick={()=>open(c)}><Paperclip size={15}/>{items.length} {items.length===1?'source':'sources'} <ArrowRight size={14}/></button></div>
    </div></article>
  }
  return <>
  <header><div className="wrap spread nav"><div className="row identity"><div className="brand"><Stack size={29} weight="fill"/>WhatShipped</div><span className="divider"/><a href={repo} target="_blank" rel="noreferrer"><GithubLogo size={17} weight="fill"/>Alfred768 / WhatShipped<ArrowUpRight size={13}/></a></div>
    <div className="row actions"><button className="quiet" onClick={info} aria-label="Report details"><Info size={18}/><span>Report details</span></button><button onClick={copy} className="solid"><Copy size={17}/>Copy report</button></div>
  </div></header>
  <main className="wrap">
    <div className="spread page"><div><h1>Weekly delivery report</h1><div className="meta"><GitBranch size={16}/>main<span>·</span>{r.changes.length} {r.changes.length===1?'change':'changes'}{prCount>0&&<><span>·</span><GitPullRequest size={15}/>{prCount} merged {prCount===1?'PR':'PRs'}</>}<span>·</span>{r.mode}</div></div>
    <div className="row tools"><button className="outline" onClick={()=>show({type:'dates'})}><CalendarBlank size={16}/>{period(r)}<CaretDown size={12}/></button>
    <button className="outline" disabled={busy} onClick={()=>generate()}><ArrowsClockwise size={16}/>{busy?'Working…':offline?'Rebuild report':'Generate report'}</button></div></div>
    {error&&<p role="alert" className="error">{error}</p>}
    {!!r.warnings.length&&<button className="error" onClick={info}><WarningCircle/>Partial coverage · View {r.warnings.length} warnings</button>}
    <section className="brief"><div className="art" aria-hidden="true"><svg viewBox="0 0 450 164" preserveAspectRatio="none">{Array.from({length:33},(_,i)=><path key={i} d={'M -20 '+(150+i)+' C 116 '+(216-i*5)+' 173 '+(-73+i*6)+' 295 '+(48+i*3)+' S 423 '+(-20+i*5)+' 483 '+(-85+i*5)} stroke="currentColor" fill="none" strokeWidth="1"/>)}</svg></div>
    <h2><Sparkle weight="fill" size={18}/>Executive summary</h2><p>{summary(r)}</p></section>
    <div className="layout"><div className="card feed">
      <div className="spread heading"><h2>{filter==='all'?'What shipped':nameOf(r,filter)}</h2>
      {filter!=='all'?<button className="quiet" onClick={()=>setFilter('all')}>Show all <X/></button>:<span>{matches.length} {matches.length===1?'update':'updates'}</span>}</div>
      {related.map(entry)}
      {other.length>0&&<><h2 className="sub">Other contributions</h2>{other.map(entry)}</>}
      {matches.length===0&&<p className="empty">No contributions here. Select another period or remove the milestone filter.
        {!offline&&!r.cards.length&&<button className="option" onClick={()=>generate(...firstWeek)}>Replay the original build week <ArrowRight/></button>}</p>}
    </div>
    <aside>
      <section className="card goals"><h2><Flag weight="duotone" size={20}/>Milestones</h2>
        {r.goals.length===0&&<p>No milestones defined for this period.</p>}
        {r.goals.map(g=><button className={'milestone '+(filter===g.id?'selected':'')} key={g.id} onClick={()=>setFilter(filter===g.id?'all':g.id)} aria-pressed={filter===g.id}>
          <span className="spread goal-name">{g.name}<ArrowUpRight size={15}/></span>
          <span className={g.result==='passed'?'good':'amber'}>{g.result==='passed'?<CheckCircle weight="fill" size={16}/>:<Clock size={15}/>}{g.status} · {g.delta}</span>
          <span className="criterion">{g.criterion}</span>
        </button>)}
      </section>
      {!!proposed.length&&<section className="card reviews">
        <h2><LinkSimple size={20}/>{pending.length?'Review suggested link':'Reviewed links'}{pending.length>0&&<span className="bubble">{pending.length}</span>}</h2>
        {proposed.map(c=><div className="decision" key={c.key}>
        <button className="headline" onClick={()=>open(c)}>{c.title} <ArrowUpRight size={15}/></button>
        {category(r,c)==='pending'?<><p>{c.why}</p><div className="target"><Flag size={14}/>{nameOf(r,c.candidate)}</div>
        <div className="row choices"><button disabled={busy} className="outline" onClick={()=>review(c,'reject')}><X/>Reject</button>
        <button disabled={busy} className="outline confirm" onClick={()=>review(c,'confirm')}><Check/>Confirm</button></div></>:
        <><p>{r.decisions[c.key]==='confirm'?'Confirmed':'Rejected'} · {nameOf(r,category(r,c))}</p>
        <button className="undo" disabled={busy} onClick={()=>review(c,'undo')}><ArrowCounterClockwise/>Undo</button></>}</div>)}
      </section>}
      <div className="note"><strong>Release status</strong><p>Production availability is unconfirmed. This report covers code and recorded checks.</p></div>
    </aside></div>
    <footer className="spread"><button className="quiet" onClick={info}><Info size={16}/>{offline?'Offline snapshot':'Local report'} · View coverage</button><button className="quiet" onClick={download}><DownloadSimple size={16}/>Download report</button></footer>
  </main>
  {panel&&<Drawer report={r} panel={panel} close={()=>show(null)} generate={generate}/>}
  {notice&&<div className="notice" role="status"><CheckCircle weight="fill" size={18}/>{notice}</div>}
  </>
}
createRoot(document.getElementById('app')!).render(<App/>)

